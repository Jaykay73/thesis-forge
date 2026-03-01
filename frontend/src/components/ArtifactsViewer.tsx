import { useState } from 'react';
import { Search, ChevronDown, ChevronRight, Database } from 'lucide-react';
import api from '../api';

interface ArtifactsViewerProps {
    showToast: (message: string, type: 'success' | 'error' | 'warning') => void;
}

interface Artifact {
    type: string;
    agent: string;
    timestamp: string;
    payload: Record<string, unknown>;
}

export default function ArtifactsViewer({ showToast }: ArtifactsViewerProps) {
    const [taskId, setTaskId] = useState('');
    const [artifacts, setArtifacts] = useState<Artifact[]>([]);
    const [loading, setLoading] = useState(false);
    const [expanded, setExpanded] = useState<Set<number>>(new Set());

    async function handleSearch(e: React.FormEvent) {
        e.preventDefault();

        if (!taskId.trim()) {
            showToast('Please enter a task ID', 'warning');
            return;
        }

        setLoading(true);
        const result = await api.getArtifacts(taskId);
        setLoading(false);

        if (result.error) {
            showToast(result.error, 'error');
            setArtifacts([]);
            return;
        }

        const data = result.data as { artifacts: Artifact[] };
        setArtifacts(data.artifacts || []);

        if (data.artifacts?.length === 0) {
            showToast('No artifacts found for this task', 'warning');
        }
    }

    function toggleExpanded(index: number) {
        const newExpanded = new Set(expanded);
        if (newExpanded.has(index)) {
            newExpanded.delete(index);
        } else {
            newExpanded.add(index);
        }
        setExpanded(newExpanded);
    }

    function getAgentColor(agent: string) {
        const colors: Record<string, string> = {
            'Planner': 'bg-blue-500/20 text-blue-400 border-blue-500/30',
            'Retriever': 'bg-green-500/20 text-green-400 border-green-500/30',
            'Writer': 'bg-purple-500/20 text-purple-400 border-purple-500/30',
            'CitationVerifier': 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30',
            'Paraphraser': 'bg-orange-500/20 text-orange-400 border-orange-500/30',
            'Evaluator': 'bg-pink-500/20 text-pink-400 border-pink-500/30',
        };
        return colors[agent] || 'bg-gray-500/20 text-gray-400 border-gray-500/30';
    }

    return (
        <div className="space-y-6">
            {/* Search */}
            <div className="glass-card rounded-xl p-6">
                <h2 className="text-xl font-bold text-white mb-4">Artifacts Viewer</h2>
                <p className="text-purple-300 text-sm mb-4">
                    View agent artifacts generated during thesis generation. Enter the task ID from a generation response.
                </p>

                <form onSubmit={handleSearch} className="flex gap-3">
                    <div className="flex-1 relative">
                        <Database className="absolute left-3 top-1/2 -translate-y-1/2 text-purple-400" size={18} />
                        <input
                            type="text"
                            placeholder="Enter task ID (e.g., session_abc123def456)"
                            value={taskId}
                            onChange={(e) => setTaskId(e.target.value)}
                            className="w-full pl-10 pr-4 py-2.5 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                        />
                    </div>
                    <button
                        type="submit"
                        disabled={loading}
                        className="flex items-center gap-2 px-6 py-2.5 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:opacity-50"
                    >
                        {loading ? (
                            <div className="spinner"></div>
                        ) : (
                            <>
                                <Search size={18} />
                                Search
                            </>
                        )}
                    </button>
                </form>
            </div>

            {/* Artifacts List */}
            {artifacts.length > 0 && (
                <div className="space-y-3">
                    <h3 className="text-lg font-semibold text-white">
                        Found {artifacts.length} artifact{artifacts.length !== 1 ? 's' : ''}
                    </h3>

                    {artifacts.map((artifact, index) => (
                        <div key={index} className="glass-card rounded-xl overflow-hidden">
                            <button
                                onClick={() => toggleExpanded(index)}
                                className="w-full px-5 py-4 flex items-center justify-between hover:bg-purple-600/10 transition-all"
                            >
                                <div className="flex items-center gap-3">
                                    {expanded.has(index) ? (
                                        <ChevronDown className="text-purple-400" size={20} />
                                    ) : (
                                        <ChevronRight className="text-purple-400" size={20} />
                                    )}
                                    <span className={`px-3 py-1 rounded-full text-xs font-medium border ${getAgentColor(artifact.agent)}`}>
                                        {artifact.agent}
                                    </span>
                                    <span className="text-white font-medium">{artifact.type}</span>
                                </div>
                                <span className="text-purple-400 text-sm">
                                    {new Date(artifact.timestamp).toLocaleString()}
                                </span>
                            </button>

                            {expanded.has(index) && (
                                <div className="px-5 pb-4 border-t border-purple-500/20">
                                    <pre className="mt-4 p-4 bg-purple-950/50 rounded-lg overflow-x-auto text-sm text-purple-200 font-mono">
                                        {JSON.stringify(artifact.payload, null, 2)}
                                    </pre>
                                </div>
                            )}
                        </div>
                    ))}
                </div>
            )}

            {/* Empty State */}
            {artifacts.length === 0 && !loading && (
                <div className="glass-card rounded-xl p-12 text-center">
                    <Database className="mx-auto text-purple-400 mb-4" size={48} />
                    <p className="text-purple-300">Enter a task ID to view artifacts</p>
                    <p className="text-purple-400 text-sm mt-1">
                        Task IDs are returned in thesis generation responses
                    </p>
                </div>
            )}
        </div>
    );
}
