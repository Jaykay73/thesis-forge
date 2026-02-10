"""
Project Context Configuration for ThesisForge
This module contains the detailed project specification for the autonomous lawn mower
final year project. This context is used by agents to generate accurate, technically
rigorous thesis content.
"""

PROJECT_CONTEXT = {
    "project_title": "Autonomous Lawn Mower Intelligent System",
    "project_type": "Final Year Engineering Project",
    "domain": "Robotics & Embedded Systems",
    
    # Academic Context
    "academic": {
        "style": "IEEE/Academic",
        "chapters": ["Introduction", "Literature Review", "Methodology", "Results and Discussion", "Conclusion"],
        "expectations": [
            "Safety-first principles",
            "Real-time constraints",
            "Academic rigor",
            "Examiner-aware explanations",
            "Mathematical and conceptual algorithm explanations"
        ]
    },
    
    # System Overview
    "system_overview": {
        "autonomy_level": "Fully autonomous after start, with manual override capability",
        "target_environment": "Residential lawns and sports fields",
        "operating_conditions": {
            "terrain": "Flat, dry terrain",
            "lighting": "Daylight operation only",
            "restrictions": ["No rain", "No puddles", "No night operation"]
        },
        "safety_features": [
            "Physical emergency stop",
            "Digital emergency stop",
            "Watchdog/Dead-man's switch",
            "Ultrasonic sensor override"
        ]
    },
    
    # Hardware Architecture
    "hardware": {
        "high_level_controller": {
            "device": "Raspberry Pi 5",
            "specs": "4GB RAM",
            "responsibilities": [
                "Real-time computer vision (object detection)",
                "Navigation logic",
                "Coverage mapping (grid-based)",
                "Web app backend",
                "Decision-making"
            ],
            "ml_framework": "TensorFlow Lite",
            "models": ["YOLO Nano", "MobileNet-SSD (INT8 quantized)"],
            "camera": "Raspberry Pi camera module",
            "communication": "Serial (USB) to Arduino",
            "heartbeat_interval": "100ms"
        },
        "low_level_controller": {
            "device": "Arduino Uno",
            "responsibilities": [
                "Motor control",
                "Ultrasonic sensor processing",
                "Blade control",
                "Emergency stops",
                "Real-time PID motor control"
            ],
            "sensors": [
                "3 Ultrasonic sensors (Front-Left, Front-Center, Front-Right)",
                "Wheel encoders",
                "IMU (gyro + accelerometer)"
            ],
            "drivers": "BTS7960 motor drivers",
            "safety": {
                "watchdog": True,
                "heartbeat_timeout": "500ms",
                "failsafe_action": "Emergency stop"
            }
        }
    },
    
    # Computer Vision & AI
    "computer_vision": {
        "task": "Object Detection",
        "detection_classes": {
            "highest_priority": ["Person", "Pet"],
            "priority_action": "Immediate stop",
            "other_classes": ["Hard obstacles (rocks, trees, furniture)"]
        },
        "performance_targets": {
            "fps": "10-15",
            "inference_latency": "< 70ms",
            "optimization": "Recall prioritized over precision"
        },
        "optimizations": [
            "INT8 quantization",
            "Low-resolution inference (224-320px)",
            "Model pruning"
        ]
    },
    
    # Navigation & Coverage
    "navigation": {
        "localization": "Odometry + IMU (no GPS)",
        "boundary_detection": "Visual AprilTags at field edges",
        "coverage_strategy": {
            "phase_1": "Random bounce (fail-safe)",
            "phase_2": "Zig-zag (boustrophedon) pattern"
        },
        "coverage_tracking": {
            "method": "Grid-based map on Raspberry Pi",
            "target_completion": "95-98% coverage"
        },
        "obstacle_handling": {
            "immediate_danger": "Stop",
            "small_static": "Avoid",
            "large_obstacles": "Re-route"
        },
        "return_home": "Visual markers"
    },
    
    # Safety & Failure Modes
    "safety": {
        "priority_hierarchy": [
            "Emergency stop (hardware)",
            "Ultrasonic sensors (override vision)",
            "Vision-based detection",
            "Autonomous navigation"
        ],
        "blade_stop_conditions": [
            "Obstacle < 15cm",
            "Camera fails",
            "Heartbeat lost",
            "IMU tilt > 25°"
        ],
        "failure_responses": {
            "vision_failure": "Slow ultrasonic-only mode",
            "localization_failure": "Stop and alert",
            "motor_failure": "Total shutdown"
        }
    },
    
    # Web Application
    "web_application": {
        "hosting": "Local-hosted",
        "communication": "WebSockets",
        "features": [
            "Start/Stop control",
            "Manual override",
            "Directional control",
            "Live video feed",
            "Telemetry (distance, speed, coverage)",
            "System logs"
        ],
        "priority_model": "Manual control > Safety stop > Autonomous mode"
    },
    
    # Testing & Validation
    "testing": {
        "simulation": "Webots",
        "metrics": [
            "Obstacle avoidance success rate",
            "Stop distance",
            "Coverage efficiency",
            "False trigger rate"
        ],
        "phases": ["Simulation testing", "Real-world testing after tuning"]
    },
    
    # Writing Guidelines
    "writing_guidelines": {
        "rules": [
            "Do NOT invent fake citations",
            "Do NOT oversimplify engineering explanations",
            "Do NOT suggest features outside the defined scope",
            "Use clear headings and structured explanations",
            "Think like an examiner and systems engineer"
        ],
        "response_style": [
            "Precise",
            "Technical", 
            "Structured",
            "Examiner-aware",
            "Practical",
            "No fluff"
        ]
    }
}

# System architecture components for documentation
SYSTEM_COMPONENTS = {
    "raspberry_pi": {
        "role": "High-Level Intelligence",
        "key_algorithms": [
            "Object detection (YOLO/MobileNet)",
            "Grid-based coverage planning",
            "Path planning with obstacle avoidance",
            "AprilTag detection for localization"
        ]
    },
    "arduino": {
        "role": "Low-Level Control & Safety",
        "key_algorithms": [
            "PID motor control",
            "Ultrasonic distance measurement",
            "Watchdog timer implementation",
            "Emergency stop logic"
        ]
    },
    "communication": {
        "protocol": "Serial UART",
        "heartbeat": "100ms interval",
        "timeout": "500ms for failsafe trigger"
    }
}

# Technical specifications for thesis writing
TECHNICAL_SPECS = {
    "processing": {
        "inference_target": "10-15 FPS",
        "latency_target": "< 70ms",
        "resolution": "224-320px"
    },
    "sensors": {
        "ultrasonic_count": 3,
        "minimum_stop_distance": "15cm",
        "tilt_threshold": "25°"
    },
    "coverage": {
        "target_efficiency": "95-98%",
        "mapping_method": "Grid-based"
    }
}

def get_project_summary() -> str:
    """Generate a project summary for LLM context"""
    return """
    AUTONOMOUS LAWN MOWER INTELLIGENT SYSTEM - PROJECT CONTEXT
    
    This is a final year engineering project for a fully autonomous lawn mower.
    
    ARCHITECTURE:
    - Raspberry Pi 5: High-level AI, vision, navigation, web backend
    - Arduino Uno: Low-level motor control, sensors, safety
    - Communication: Serial with 100ms heartbeat (500ms timeout for emergency stop)
    
    KEY FEATURES:
    - Object detection: YOLO Nano/MobileNet-SSD (TensorFlow Lite, INT8)
    - Navigation: Odometry + IMU, AprilTag boundary detection
    - Coverage: Boustrophedon pattern, 95-98% target
    - Safety: Hardware/software e-stop, ultrasonic override, watchdog
    
    OPERATING CONDITIONS:
    - Flat, dry terrain only
    - Daylight operation
    - No rain/puddles/night operation
    
    ACADEMIC REQUIREMENTS:
    - IEEE/academic writing style
    - Mathematical algorithm explanations
    - Safety-first design principles
    - Real-time constraint awareness
    """

def get_chapter_context(chapter: str) -> dict:
    """Get specific context for each thesis chapter"""
    chapter_contexts = {
        "introduction": {
            "focus": [
                "Background on autonomous systems and robotics",
                "Problem statement: manual lawn care inefficiency",
                "Objectives of the autonomous mower system",
                "Scope: residential/sports fields, daylight, dry conditions"
            ],
            "key_points": [
                "Cyber-physical intelligent system",
                "Two-tier architecture (Pi + Arduino)",
                "Safety-critical design philosophy"
            ]
        },
        "literature_review": {
            "focus": [
                "Existing autonomous mower solutions (Husqvarna, Robomow)",
                "Computer vision on edge devices",
                "Sensor fusion techniques",
                "Coverage path planning algorithms",
                "Safety standards for autonomous robots"
            ],
            "compare_with": PROJECT_CONTEXT["hardware"]
        },
        "methodology": {
            "focus": [
                "System architecture design",
                "Hardware selection rationale",
                "Software architecture (ROS-free, custom)",
                "Algorithm descriptions with mathematics",
                "Safety mechanism design"
            ],
            "algorithms": [
                "PID control for motors",
                "Boustrophedon coverage planning",
                "Object detection pipeline",
                "Sensor fusion (odometry + IMU)",
                "Watchdog timer implementation"
            ]
        },
        "results": {
            "focus": [
                "Simulation results (Webots)",
                "Obstacle avoidance metrics",
                "Coverage efficiency measurements",
                "Inference performance benchmarks",
                "Safety system response times"
            ],
            "metrics": TECHNICAL_SPECS
        },
        "conclusion": {
            "focus": [
                "Achievement of objectives",
                "Limitations acknowledged",
                "Future work suggestions"
            ],
            "future_work": [
                "GPS integration for larger fields",
                "Night operation with IR sensors",
                "Cloud connectivity for fleet management",
                "Weather-resistant design"
            ]
        }
    }
    return chapter_contexts.get(chapter.lower(), {})
