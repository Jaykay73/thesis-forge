import { useState, useEffect } from 'react';
import { Activity, Server, Cpu, CheckCircle, XCircle, FileText, Database } from 'lucide-react';
import api from '../api';

interface DashboardProps {
    showToast: (message: string, type: 'success' | 'error' | 'warning') => void;
}

interface DocStats {
    total_documents: number;
    total_chunks: number;
    pinecone?: {
        total_vectors?: number;
    };
}

export default function Dashboard({ showToast }: DashboardProps) {
    const [systemInfo, setSystemInfo] = useState<Record<string, unknown> | null>(null);
    const [health, setHealth] = useState<{ status: string } | null>(null);
    const [docStats, setDocStats] = useState<DocStats | null>(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        loadData();
    }, []);

    async function loadData() {
        setLoading(true);

        const [infoRes, healthRes, statsRes] = await Promise.all([
            api.getSystemInfo(),
            api.getHealth(),
            api.getDocumentStats()
        ]);

        if (infoRes.data) setSystemInfo(infoRes.data);
        if (healthRes.data) setHealth(healthRes.data);
        if (statsRes.data) setDocStats(statsRes.data as DocStats);

        if (infoRes.error || healthRes.error) {
            showToast('Failed to connect to ThesisForge API', 'error');
        }

        setLoading(false);
    }

    if (loading) {
        return (
            <div className="flex items-center justify-center h-64">
                <div className="spinner"></div>
            </div>
        );
    }

    const isHealthy = health?.status === 'healthy';
    const config = (systemInfo?.config as Record<string, unknown>) || {};

    return (
        <div className="space-y-6">
            {/* Header */}
            <div className="glass-card rounded-xl p-6">
                <div className="flex items-center justify-between">
                    <div>
                        <h2 className="text-2xl font-bold text-white">System Dashboard</h2>
                        <p className="text-purple-300 mt-1">ThesisForge API Status & Configuration</p>
                    </div>
                    <div className={`flex items-center gap-2 px-4 py-2 rounded-full ${isHealthy ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'}`}>
                        {isHealthy ? <CheckCircle size={20} /> : <XCircle size={20} />}
                        <span className="font-medium">{isHealthy ? 'Healthy' : 'Offline'}</span>
                    </div>
                </div>
            </div>

            {/* Stats Grid */}
            <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-5 gap-4">
                <div className="glass-card rounded-xl p-5">
                    <div className="flex items-center gap-3">
                        <div className="w-12 h-12 bg-purple-600/30 rounded-lg flex items-center justify-center">
                            <Server className="text-purple-400" size={24} />
                        </div>
                        <div>
                            <p className="text-purple-300 text-sm">API URL</p>
                            <p className="text-white font-mono text-sm">127.0.0.1:8000</p>
                        </div>
                    </div>
                </div>

                <div className="glass-card rounded-xl p-5">
                    <div className="flex items-center gap-3">
                        <div className="w-12 h-12 bg-purple-600/30 rounded-lg flex items-center justify-center">
                            <Activity className="text-purple-400" size={24} />
                        </div>
                        <div>
                            <p className="text-purple-300 text-sm">Version</p>
                            <p className="text-white font-semibold">{String(systemInfo?.version || 'N/A')}</p>
                        </div>
                    </div>
                </div>

                <div className="glass-card rounded-xl p-5">
                    <div className="flex items-center gap-3">
                        <div className="w-12 h-12 bg-purple-600/30 rounded-lg flex items-center justify-center">
                            <Cpu className="text-purple-400" size={24} />
                        </div>
                        <div>
                            <p className="text-purple-300 text-sm">LLM Provider</p>
                            <p className="text-white font-semibold">{String(config.llm_provider || 'N/A')}</p>
                        </div>
                    </div>
                </div>

                <div className="glass-card rounded-xl p-5">
                    <div className="flex items-center gap-3">
                        <div className="w-12 h-12 bg-green-600/30 rounded-lg flex items-center justify-center">
                            <FileText className="text-green-400" size={24} />
                        </div>
                        <div>
                            <p className="text-purple-300 text-sm">Documents</p>
                            <p className="text-white font-semibold">{docStats?.total_documents ?? 0}</p>
                        </div>
                    </div>
                </div>

                <div className="glass-card rounded-xl p-5">
                    <div className="flex items-center gap-3">
                        <div className="w-12 h-12 bg-blue-600/30 rounded-lg flex items-center justify-center">
                            <Database className="text-blue-400" size={24} />
                        </div>
                        <div>
                            <p className="text-purple-300 text-sm">Vectors</p>
                            <p className="text-white font-semibold">{docStats?.pinecone?.total_vectors ?? docStats?.total_chunks ?? 0}</p>
                        </div>
                    </div>
                </div>
            </div>

            {/* Configuration */}
            <div className="glass-card rounded-xl p-6">
                <h3 className="text-lg font-semibold text-white mb-4">Configuration</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {Object.entries(config).map(([key, value]) => (
                        <div key={key} className="flex justify-between items-center py-2 border-b border-purple-500/20">
                            <span className="text-purple-300 text-sm">{key.replace(/_/g, ' ')}</span>
                            <span className="text-white font-mono text-sm">{String(value)}</span>
                        </div>
                    ))}
                </div>
            </div>

            {/* Endpoints */}
            <div className="glass-card rounded-xl p-6">
                <h3 className="text-lg font-semibold text-white mb-4">Available Endpoints</h3>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
                    {['thesis', 'documents', 'bibliography', 'docs'].map(endpoint => (
                        <a
                            key={endpoint}
                            href={`http://127.0.0.1:8000/${endpoint === 'docs' ? endpoint : ''}`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="px-4 py-3 bg-purple-600/20 rounded-lg text-purple-300 hover:bg-purple-600/40 hover:text-white transition-all text-center"
                        >
                            /{endpoint}
                        </a>
                    ))}
                </div>
            </div>
        </div>
    );
}
