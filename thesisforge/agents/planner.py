"""
Planner Agent - Breaks down thesis requests into structured tasks
"""

from typing import Any, Dict, List
import json

from .base import BaseAgent
from ..models.schemas import ArtifactType, TaskPlan, ThesisRequest
from ..config import THESIS_TEMPLATE, get_settings
from ..services.llm import get_llm_service
from ..project_context import PROJECT_CONTEXT, TECHNICAL_SPECS


class PlannerAgent(BaseAgent):
    """
    Planner Agent: Decomposes user thesis requests into structured tasks.
    
    Responsibilities:
    - Parse user request
    - Match against thesis template structure
    - Generate retrieval keywords
    - Define verification rules
    - Output structured task plan
    
    Does NOT write thesis text.
    """
    
    def __init__(self):
        super().__init__("Planner")
        self.settings = get_settings()
        self.llm_service = get_llm_service()
    
    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute planning for a thesis request.
        
        Args:
            input_data: Contains 'request' (ThesisRequest or dict)
            
        Returns:
            Dict containing task plans for each section
        """
        await self.validate_input(input_data, ["request"])
        
        # Parse request
        request_data = input_data["request"]
        if isinstance(request_data, dict):
            request = ThesisRequest(**request_data)
        else:
            request = request_data
        
        # Get chapter info from template
        chapter_key = f"chapter_{request.chapter}"
        if chapter_key not in THESIS_TEMPLATE:
            raise ValueError(f"Invalid chapter number: {request.chapter}")
        
        chapter_info = THESIS_TEMPLATE[chapter_key]
        
        # Determine which sections to plan
        sections = request.sections or chapter_info["sections"]
        
        # Generate task plans
        task_plans = []
        
        for section in sections:
            # Generate retrieval keywords using LLM
            keywords = await self._generate_keywords(request.topic, section, chapter_info["title"])
            
            # Calculate minimum sources required
            min_sources = self._calculate_min_sources(section, request.word_count)
            
            # Create task plan
            task_id = self.generate_task_id()
            self.set_task_id(task_id)
            
            plan = TaskPlan(
                task_id=task_id,
                section_name=section,
                chapter=request.chapter,
                retrieval_keywords=keywords,
                required_sources_min=min_sources,
                verification_rules={
                    "min_similarity": self.settings.verification_threshold,
                    "plagiarism_warning": self.settings.plagiarism_warning_threshold,
                    "plagiarism_block": self.settings.plagiarism_block_threshold
                },
                word_count_target=request.word_count // len(sections)
            )
            
            task_plans.append(plan)
            
            # Log artifact
            self.log_and_save(
                artifact_type=ArtifactType.PLAN,
                payload={
                    "task_plan": plan.model_dump(),
                    "chapter_title": chapter_info["title"],
                    "topic": request.topic,
                    "style": request.style
                }
            )
        
        return {
            "status": "success",
            "chapter": request.chapter,
            "chapter_title": chapter_info["title"],
            "task_plans": [p.model_dump() for p in task_plans],
            "total_sections": len(task_plans)
        }
    
    async def _generate_keywords(
        self, 
        topic: str, 
        section: str, 
        chapter_title: str
    ) -> List[str]:
        """Generate 8-12 focused retrieval keywords for a section"""
        
        # Start with project-specific technical keywords
        project_keywords = self._get_project_keywords(section, chapter_title)
        
        prompt = f"""Generate 10 highly specific search keywords for finding academic sources about:

Topic: {topic}
Chapter: {chapter_title}
Section: {section}

PROJECT CONTEXT (use these technical terms):
- Hardware: Raspberry Pi 5, Arduino Uno, BTS7960 motor driver, ultrasonic sensors, IMU, wheel encoders
- AI/Vision: YOLO, MobileNet-SSD, TensorFlow Lite, object detection, computer vision, INT8 quantization
- Algorithms: PID control, path planning, boustrophedon coverage, odometry, sensor fusion
- Safety: emergency stop, watchdog timer, fail-safe systems, obstacle avoidance
- Application: autonomous lawn mower, robotic mowing, navigation, localization

Return ONLY a JSON array of exactly 10 keyword strings. Be SPECIFIC and TECHNICAL.
Each keyword should be different and cover different aspects:
- 3 keywords about hardware components (Raspberry Pi, Arduino, sensors, motors)
- 3 keywords about AI/algorithms (YOLO, path planning, PID control)
- 2 keywords about the application domain (lawn mower automation, outdoor robots)
- 2 keywords about general concepts (embedded systems, robotics)

Example: ["Raspberry Pi robotics", "YOLO object detection edge", "autonomous lawn mower", "PID controller tuning", "ultrasonic sensor navigation", "MobileNet embedded inference", "boustrophedon coverage algorithm", "Arduino motor driver", "outdoor mobile robots", "real-time obstacle detection"]
"""
        
        try:
            result = await self.llm_service.generate_structured(
                prompt=prompt,
                system_prompt="You are an academic research assistant specializing in robotics and embedded systems. Generate exactly 10 precise, technical search keywords.",
                temperature=0.4
            )
            
            llm_keywords = []
            if isinstance(result, list):
                llm_keywords = result[:12]
            elif isinstance(result, dict) and "keywords" in result:
                llm_keywords = result["keywords"][:12]
            
            # Combine: 6 from project context + up to 6 from LLM = 8-12 total
            selected_project = project_keywords[:6]
            selected_llm = [kw for kw in llm_keywords if kw not in selected_project][:6]
            
            all_keywords = selected_project + selected_llm
            return all_keywords  # Return 8-12 keywords
                
        except Exception:
            return project_keywords[:12]
    
    def _get_project_keywords(self, section: str, chapter_title: str) -> List[str]:
        """Get project-specific keywords based on section and chapter"""
        section_lower = section.lower()
        chapter_lower = chapter_title.lower()
        
        # Base keywords always included
        base_keywords = [
            "autonomous lawn mower",
            "robotic lawn mowing",
            "mobile robot navigation"
        ]
        
        # Hardware keywords
        hardware_keywords = [
            "Raspberry Pi robotics",
            "Arduino motor control", 
            "embedded systems robots",
            "ultrasonic obstacle detection",
            "IMU sensor fusion",
            "BTS7960 motor driver"
        ]
        
        # AI/Vision keywords
        ai_keywords = [
            "YOLO object detection",
            "MobileNet-SSD edge computing",
            "TensorFlow Lite embedded",
            "real-time object detection",
            "computer vision robots",
            "INT8 quantization neural network"
        ]
        
        # Algorithm keywords
        algorithm_keywords = [
            "PID controller tuning",
            "boustrophedon path planning",
            "coverage path planning algorithms",
            "odometry localization",
            "sensor fusion robotics",
            "AprilTag fiducial markers"
        ]
        
        # Safety keywords
        safety_keywords = [
            "robot safety systems",
            "emergency stop mechanism",
            "watchdog timer embedded",
            "fail-safe control systems",
            "obstacle avoidance algorithms"
        ]
        
        # Section-specific keyword selection
        keywords = base_keywords.copy()
        
        if "background" in section_lower or "introduction" in section_lower:
            keywords.extend([
                "autonomous robots overview",
                "lawn care automation",
                "robotic mower technology",
                "cyber-physical systems"
            ])
            keywords.extend(hardware_keywords[:3])
            
        elif "problem" in section_lower:
            keywords.extend([
                "manual lawn care challenges",
                "lawn maintenance automation",
                "robotic mower benefits"
            ])
            
        elif "objective" in section_lower or "aim" in section_lower:
            keywords.extend(hardware_keywords[:2])
            keywords.extend(ai_keywords[:2])
            keywords.extend(algorithm_keywords[:2])
            
        elif "scope" in section_lower or "limitation" in section_lower:
            keywords.extend([
                "embedded system constraints",
                "edge computing limitations",
                "outdoor robot challenges"
            ])
            
        elif "literature" in section_lower or "review" in section_lower:
            keywords.extend(hardware_keywords)
            keywords.extend(ai_keywords)
            keywords.extend(algorithm_keywords)
            keywords.extend([
                "Husqvarna Automower",
                "Robomow autonomous",
                "commercial robotic mowers"
            ])
            
        elif "method" in section_lower or "architecture" in section_lower or "design" in section_lower:
            keywords.extend(hardware_keywords)
            keywords.extend(ai_keywords)
            keywords.extend(algorithm_keywords)
            keywords.extend(safety_keywords)
            
        elif "algorithm" in section_lower:
            keywords.extend(algorithm_keywords)
            keywords.extend(ai_keywords)
            
        elif "result" in section_lower or "evaluation" in section_lower:
            keywords.extend([
                "robot performance evaluation",
                "obstacle avoidance accuracy",
                "coverage efficiency metrics",
                "inference latency benchmarks"
            ])
            
        elif "safety" in section_lower:
            keywords.extend(safety_keywords)
            keywords.extend([
                "robot safety standards",
                "IEC 62443 safety",
                "autonomous vehicle safety"
            ])
        
        # Add chapter-specific keywords
        if "1" in chapter_lower or "introduction" in chapter_lower:
            keywords.extend(["project motivation", "research objectives"])
        elif "2" in chapter_lower or "literature" in chapter_lower:
            keywords.extend(["systematic review", "state of the art"])
        elif "3" in chapter_lower or "method" in chapter_lower:
            keywords.extend(["system implementation", "hardware software integration"])
        elif "4" in chapter_lower or "result" in chapter_lower:
            keywords.extend(["experimental results", "performance analysis"])
        elif "5" in chapter_lower or "conclusion" in chapter_lower:
            keywords.extend(["future work robotics", "research contributions"])
        
        return list(set(keywords))  # Remove duplicates
    
    def _fallback_keywords(self, topic: str, section: str) -> List[str]:
        """Generate comprehensive keywords without LLM"""
        # Get project-specific keywords
        keywords = self._get_project_keywords(section, "")
        
        # Extract key terms from topic
        topic_words = [w.strip() for w in topic.split() if len(w) > 3]
        section_words = [w.strip() for w in section.split() if len(w) > 3]
        
        keywords.extend(topic_words)
        keywords.extend(section_words)
        
        return list(set(keywords))[:20]  # Remove duplicates, limit to 20
    def _calculate_min_sources(self, section: str, total_word_count: int) -> int:
        """Calculate minimum sources needed for a section"""
        section_lower = section.lower()
        
        # Literature review sections need more sources
        if "review" in section_lower or "empirical" in section_lower:
            return max(5, min(8, total_word_count // 300))
        
        # Background and conceptual sections
        if "background" in section_lower or "conceptual" in section_lower:
            return max(3, min(5, total_word_count // 400))
        
        # Methods sections need fewer but specific sources
        if "method" in section_lower or "algorithm" in section_lower:
            return max(2, min(4, total_word_count // 500))
        
        # Default - keep it low to avoid data gaps
        return 3
