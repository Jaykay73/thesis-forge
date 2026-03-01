import { useState } from 'react';
import { Send, Trash2, Copy, Download, AlertTriangle, CheckCircle, Loader2, Sparkles } from 'lucide-react';
import api from '../api';

interface ThesisGeneratorProps {
    showToast: (message: string, type: 'success' | 'error' | 'warning') => void;
}

interface GenerationResult {
    status: string;
    task_id?: string;
    chapter_output?: {
        text: string;
        word_count: number;
        plagiarism_score: number;
        sources: string[];
        inline_citations: string[];
    };
    data_gap?: {
        missing_topics: string[];
        recommended_queries: string[];
        current_source_count: number;
        required_source_count: number;
    };
    evaluation?: {
        readability_score: number;
        coherence_score: number;
        verified_claims_percent: number;
        plagiarism_score: number;
        improvement_suggestions: string[];
    };
}

export default function ThesisGenerator({ showToast }: ThesisGeneratorProps) {
    const [form, setForm] = useState({
        chapter: 2,
        topic: '',
        word_count: 500,
        sections: '',
        style: 'APA',
        additional_context: '',
        force_approve_plagiarism: false,
    });

    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState<GenerationResult | null>(null);

    function handleChange(e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) {
        const { name, value, type } = e.target;
        setForm(prev => ({
            ...prev,
            [name]: type === 'checkbox' ? (e.target as HTMLInputElement).checked :
                type === 'number' ? parseInt(value) || 0 : value
        }));
    }

    async function handleSubmit(e: React.FormEvent) {
        e.preventDefault();

        if (!form.topic.trim()) {
            showToast('Please enter a topic', 'warning');
            return;
        }

        setLoading(true);
        setResult(null);

        const sections = form.sections.trim()
            ? form.sections.split(',').map(s => s.trim()).filter(Boolean)
            : undefined;

        const response = await api.generateThesis({
            chapter: form.chapter,
            topic: form.topic,
            word_count: form.word_count,
            sections,
            style: form.style,
            additional_context: form.additional_context || undefined,
            force_approve_plagiarism: form.force_approve_plagiarism,
        });

        setLoading(false);

        if (response.error) {
            showToast(response.error, 'error');
            return;
        }

        setResult(response.data as GenerationResult);
        showToast('Thesis generated successfully!', 'success');
    }

    function clearForm() {
        setForm({
            chapter: 2,
            topic: '',
            word_count: 500,
            sections: '',
            style: 'APA',
            additional_context: '',
            force_approve_plagiarism: false,
        });
        setResult(null);
    }

    function fillSample() {
        setForm({
            chapter: 2,
            topic: 'Retrieval-Augmented Generation in Academic Writing',
            word_count: 500,
            sections: 'Conceptual Review',
            style: 'APA',
            additional_context: 'Focus on RAG applications in thesis writing and citation verification',
            force_approve_plagiarism: false,
        });
    }

    function copyToClipboard(text: string) {
        navigator.clipboard.writeText(text);
        showToast('Copied to clipboard!', 'success');
    }

    function downloadAsText(text: string) {
        const blob = new Blob([text], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `thesis_chapter_${form.chapter}.txt`;
        a.click();
        URL.revokeObjectURL(url);
        showToast('Downloaded!', 'success');
    }

    return (
        <div className="space-y-6">
            {/* Form */}
            <div className="glass-card rounded-xl p-6">
                <div className="flex items-center justify-between mb-6">
                    <h2 className="text-xl font-bold text-white">Generate Thesis</h2>
                    <button
                        onClick={fillSample}
                        className="flex items-center gap-2 px-3 py-1.5 bg-purple-600/30 text-purple-300 rounded-lg hover:bg-purple-600/50 text-sm"
                    >
                        <Sparkles size={16} />
                        Fill Sample
                    </button>
                </div>

                <form onSubmit={handleSubmit} className="space-y-4">
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                        {/* Chapter */}
                        <div>
                            <label className="block text-purple-300 text-sm mb-1">Chapter</label>
                            <select
                                name="chapter"
                                value={form.chapter}
                                onChange={handleChange}
                                className="w-full px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white focus:border-purple-500 focus:outline-none"
                            >
                                <option value={1}>Chapter 1 - Introduction</option>
                                <option value={2}>Chapter 2 - Literature Review</option>
                                <option value={3}>Chapter 3 - Methodology</option>
                                <option value={4}>Chapter 4 - Results</option>
                                <option value={5}>Chapter 5 - Conclusion</option>
                            </select>
                        </div>

                        {/* Word Count */}
                        <div>
                            <label className="block text-purple-300 text-sm mb-1">Word Count</label>
                            <input
                                type="number"
                                name="word_count"
                                value={form.word_count}
                                onChange={handleChange}
                                min={100}
                                max={5000}
                                className="w-full px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white focus:border-purple-500 focus:outline-none"
                            />
                        </div>

                        {/* Style */}
                        <div>
                            <label className="block text-purple-300 text-sm mb-1">Citation Style</label>
                            <select
                                name="style"
                                value={form.style}
                                onChange={handleChange}
                                className="w-full px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white focus:border-purple-500 focus:outline-none"
                            >
                                <option value="APA">APA</option>
                                <option value="IEEE">IEEE</option>
                                <option value="Chicago">Chicago</option>
                            </select>
                        </div>
                    </div>

                    {/* Topic */}
                    <div>
                        <label className="block text-purple-300 text-sm mb-1">Topic *</label>
                        <input
                            type="text"
                            name="topic"
                            value={form.topic}
                            onChange={handleChange}
                            placeholder="Enter your research topic..."
                            className="w-full px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                        />
                    </div>

                    {/* Sections */}
                    <div>
                        <label className="block text-purple-300 text-sm mb-1">Sections (comma-separated, optional)</label>
                        <input
                            type="text"
                            name="sections"
                            value={form.sections}
                            onChange={handleChange}
                            placeholder="e.g., Conceptual Review, Theoretical Review"
                            className="w-full px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                        />
                    </div>

                    {/* Additional Context */}
                    <div>
                        <label className="block text-purple-300 text-sm mb-1">Additional Context</label>
                        <textarea
                            name="additional_context"
                            value={form.additional_context}
                            onChange={handleChange}
                            rows={3}
                            placeholder="Any additional context or requirements..."
                            className="w-full px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none resize-none"
                        />
                    </div>

                    {/* Force Approve */}
                    <div className="flex items-center gap-2">
                        <input
                            type="checkbox"
                            name="force_approve_plagiarism"
                            checked={form.force_approve_plagiarism}
                            onChange={handleChange}
                            className="w-4 h-4 rounded border-purple-500/30 bg-purple-900/50 text-purple-600 focus:ring-purple-500"
                        />
                        <label className="text-purple-300 text-sm">Force approve plagiarism (bypass 0.6 block)</label>
                    </div>

                    {/* Buttons */}
                    <div className="flex gap-3 pt-2">
                        <button
                            type="submit"
                            disabled={loading}
                            className="flex items-center gap-2 px-6 py-2.5 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                        >
                            {loading ? <Loader2 className="animate-spin" size={20} /> : <Send size={20} />}
                            {loading ? 'Generating...' : 'Generate Thesis'}
                        </button>
                        <button
                            type="button"
                            onClick={clearForm}
                            className="flex items-center gap-2 px-4 py-2.5 bg-purple-600/30 text-purple-300 rounded-lg hover:bg-purple-600/50"
                        >
                            <Trash2 size={18} />
                            Clear
                        </button>
                    </div>
                </form>
            </div>

            {/* Results */}
            {result && (
                <div className="space-y-4">
                    {/* Status */}
                    <div className={`glass-card rounded-xl p-4 flex items-center gap-3 ${result.status === 'success' ? 'border-green-500/30' :
                            result.status === 'data_gap' ? 'border-yellow-500/30' : 'border-red-500/30'
                        }`}>
                        {result.status === 'success' ? (
                            <CheckCircle className="text-green-400" size={24} />
                        ) : (
                            <AlertTriangle className="text-yellow-400" size={24} />
                        )}
                        <div>
                            <p className="text-white font-medium">Status: {result.status}</p>
                            {result.task_id && <p className="text-purple-300 text-sm">Task ID: {result.task_id}</p>}
                        </div>
                    </div>

                    {/* Data Gap Warning */}
                    {result.data_gap && (
                        <div className="glass-card rounded-xl p-6 border-yellow-500/30 bg-yellow-900/20">
                            <h3 className="text-yellow-400 font-semibold flex items-center gap-2 mb-3">
                                <AlertTriangle size={20} />
                                DATA GAP: Insufficient Sources
                            </h3>
                            <p className="text-yellow-200 text-sm mb-3">
                                Found {result.data_gap.current_source_count} sources, need {result.data_gap.required_source_count}
                            </p>
                            <div className="space-y-2">
                                <p className="text-purple-300 text-sm">Missing topics:</p>
                                <div className="flex flex-wrap gap-2">
                                    {result.data_gap.missing_topics.map((topic, i) => (
                                        <span key={i} className="px-2 py-1 bg-yellow-600/30 text-yellow-300 rounded text-xs">{topic}</span>
                                    ))}
                                </div>
                                <p className="text-purple-300 text-sm mt-3">Recommended queries:</p>
                                <ul className="text-purple-200 text-sm list-disc list-inside">
                                    {result.data_gap.recommended_queries.map((q, i) => (
                                        <li key={i}>{q}</li>
                                    ))}
                                </ul>
                            </div>
                        </div>
                    )}

                    {/* Generated Text */}
                    {result.chapter_output?.text && (
                        <div className="glass-card rounded-xl p-6">
                            <div className="flex items-center justify-between mb-4">
                                <h3 className="text-lg font-semibold text-white">Generated Text</h3>
                                <div className="flex items-center gap-2">
                                    <span className="text-purple-300 text-sm">{result.chapter_output.word_count} words</span>
                                    <button
                                        onClick={() => copyToClipboard(result.chapter_output!.text)}
                                        className="p-2 text-purple-300 hover:text-white hover:bg-purple-600/30 rounded-lg"
                                        title="Copy"
                                    >
                                        <Copy size={18} />
                                    </button>
                                    <button
                                        onClick={() => downloadAsText(result.chapter_output!.text)}
                                        className="p-2 text-purple-300 hover:text-white hover:bg-purple-600/30 rounded-lg"
                                        title="Download"
                                    >
                                        <Download size={18} />
                                    </button>
                                </div>
                            </div>
                            <div className="bg-purple-950/50 rounded-lg p-4 max-h-96 overflow-y-auto">
                                <p className="text-purple-100 whitespace-pre-wrap text-sm leading-relaxed">
                                    {result.chapter_output.text}
                                </p>
                            </div>
                        </div>
                    )}

                    {/* Evaluation Metrics */}
                    {result.evaluation && (
                        <div className="glass-card rounded-xl p-6">
                            <h3 className="text-lg font-semibold text-white mb-4">Evaluation Metrics</h3>

                            {/* Warning banners */}
                            {result.evaluation.plagiarism_score > 0.4 && (
                                <div className="mb-4 p-3 bg-red-900/30 border border-red-500/30 rounded-lg flex items-center gap-2">
                                    <AlertTriangle className="text-red-400" size={18} />
                                    <span className="text-red-300 text-sm">High plagiarism score detected ({(result.evaluation.plagiarism_score * 100).toFixed(1)}%)</span>
                                </div>
                            )}
                            {result.evaluation.verified_claims_percent < 80 && (
                                <div className="mb-4 p-3 bg-yellow-900/30 border border-yellow-500/30 rounded-lg flex items-center gap-2">
                                    <AlertTriangle className="text-yellow-400" size={18} />
                                    <span className="text-yellow-300 text-sm">Low claim verification ({result.evaluation.verified_claims_percent.toFixed(1)}%)</span>
                                </div>
                            )}

                            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                                <div className="text-center p-3 bg-purple-900/30 rounded-lg">
                                    <p className="text-2xl font-bold text-white">{result.evaluation.readability_score.toFixed(1)}</p>
                                    <p className="text-purple-300 text-xs">Readability</p>
                                </div>
                                <div className="text-center p-3 bg-purple-900/30 rounded-lg">
                                    <p className="text-2xl font-bold text-white">{(result.evaluation.coherence_score * 100).toFixed(0)}%</p>
                                    <p className="text-purple-300 text-xs">Coherence</p>
                                </div>
                                <div className="text-center p-3 bg-purple-900/30 rounded-lg">
                                    <p className={`text-2xl font-bold ${result.evaluation.verified_claims_percent >= 80 ? 'text-green-400' : 'text-yellow-400'}`}>
                                        {result.evaluation.verified_claims_percent.toFixed(0)}%
                                    </p>
                                    <p className="text-purple-300 text-xs">Verified Claims</p>
                                </div>
                                <div className="text-center p-3 bg-purple-900/30 rounded-lg">
                                    <p className={`text-2xl font-bold ${result.evaluation.plagiarism_score < 0.4 ? 'text-green-400' : 'text-red-400'}`}>
                                        {(result.evaluation.plagiarism_score * 100).toFixed(1)}%
                                    </p>
                                    <p className="text-purple-300 text-xs">Plagiarism</p>
                                </div>
                            </div>

                            {result.evaluation.improvement_suggestions.length > 0 && (
                                <div className="mt-4">
                                    <p className="text-purple-300 text-sm mb-2">Suggestions:</p>
                                    <ul className="space-y-1">
                                        {result.evaluation.improvement_suggestions.map((s, i) => (
                                            <li key={i} className="text-purple-200 text-sm">• {s}</li>
                                        ))}
                                    </ul>
                                </div>
                            )}
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}
