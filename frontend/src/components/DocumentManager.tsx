import { useState, useEffect, useCallback } from 'react';
import { Upload, Trash2, RefreshCw, FileText, Database, AlertCircle } from 'lucide-react';
import api from '../api';

interface DocumentManagerProps {
    showToast: (message: string, type: 'success' | 'error' | 'warning') => void;
}

interface Document {
    document_id: string;
    filename: string;
    chunk_count: number;
    bib_id?: string;
    uploaded_at: string;
}

export default function DocumentManager({ showToast }: DocumentManagerProps) {
    const [documents, setDocuments] = useState<Document[]>([]);
    const [stats, setStats] = useState<{ total_documents: number; total_chunks: number } | null>(null);
    const [loading, setLoading] = useState(false);
    const [uploading, setUploading] = useState(false);
    const [deleteConfirm, setDeleteConfirm] = useState<string | null>(null);

    // Upload form
    const [uploadForm, setUploadForm] = useState({
        title: '',
        authors: '',
        year: new Date().getFullYear(),
        doi: '',
    });

    const loadDocuments = useCallback(async () => {
        setLoading(true);
        const [docsRes, statsRes] = await Promise.all([
            api.listDocuments(),
            api.getDocumentStats()
        ]);

        if (docsRes.data) {
            setDocuments((docsRes.data as { documents: Document[] }).documents || []);
        }
        if (statsRes.data) {
            setStats(statsRes.data as { total_documents: number; total_chunks: number });
        }
        if (docsRes.error) {
            showToast(docsRes.error, 'error');
        }
        setLoading(false);
    }, [showToast]);

    useEffect(() => {
        loadDocuments();
    }, [loadDocuments]);

    async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
        const file = e.target.files?.[0];
        if (!file) return;

        if (!file.name.endsWith('.pdf')) {
            showToast('Only PDF files are supported', 'warning');
            return;
        }

        setUploading(true);

        const result = await api.uploadDocument(file, {
            title: uploadForm.title || undefined,
            authors: uploadForm.authors || undefined,
            year: uploadForm.year,
            doi: uploadForm.doi || undefined,
        });

        setUploading(false);

        if (result.error) {
            showToast(result.error, 'error');
        } else {
            showToast(`Uploaded ${file.name} successfully!`, 'success');
            setUploadForm({ title: '', authors: '', year: new Date().getFullYear(), doi: '' });
            loadDocuments();
        }

        // Reset file input
        e.target.value = '';
    }

    async function handleDelete(documentId: string) {
        const result = await api.deleteDocument(documentId);

        if (result.error) {
            showToast(result.error, 'error');
        } else {
            showToast('Document deleted', 'success');
            loadDocuments();
        }

        setDeleteConfirm(null);
    }

    return (
        <div className="space-y-6">
            {/* Stats */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="glass-card rounded-xl p-5">
                    <div className="flex items-center gap-3">
                        <div className="w-12 h-12 bg-purple-600/30 rounded-lg flex items-center justify-center">
                            <FileText className="text-purple-400" size={24} />
                        </div>
                        <div>
                            <p className="text-purple-300 text-sm">Documents</p>
                            <p className="text-white text-2xl font-bold">{stats?.total_documents || 0}</p>
                        </div>
                    </div>
                </div>
                <div className="glass-card rounded-xl p-5">
                    <div className="flex items-center gap-3">
                        <div className="w-12 h-12 bg-purple-600/30 rounded-lg flex items-center justify-center">
                            <Database className="text-purple-400" size={24} />
                        </div>
                        <div>
                            <p className="text-purple-300 text-sm">Total Chunks</p>
                            <p className="text-white text-2xl font-bold">{stats?.total_chunks || 0}</p>
                        </div>
                    </div>
                </div>
            </div>

            {/* Upload Form */}
            <div className="glass-card rounded-xl p-6">
                <h3 className="text-lg font-semibold text-white mb-4">Upload Document</h3>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
                    <input
                        type="text"
                        placeholder="Title (optional)"
                        value={uploadForm.title}
                        onChange={(e) => setUploadForm(prev => ({ ...prev, title: e.target.value }))}
                        className="px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                    />
                    <input
                        type="text"
                        placeholder="Authors (comma-separated)"
                        value={uploadForm.authors}
                        onChange={(e) => setUploadForm(prev => ({ ...prev, authors: e.target.value }))}
                        className="px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                    />
                    <input
                        type="number"
                        placeholder="Year"
                        value={uploadForm.year}
                        onChange={(e) => setUploadForm(prev => ({ ...prev, year: parseInt(e.target.value) || 2024 }))}
                        className="px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                    />
                    <input
                        type="text"
                        placeholder="DOI (optional)"
                        value={uploadForm.doi}
                        onChange={(e) => setUploadForm(prev => ({ ...prev, doi: e.target.value }))}
                        className="px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                    />
                </div>

                <label className="flex flex-col items-center justify-center w-full h-32 border-2 border-purple-500/30 border-dashed rounded-lg cursor-pointer bg-purple-900/20 hover:bg-purple-900/40 transition-all">
                    <div className="flex flex-col items-center justify-center pt-5 pb-6">
                        {uploading ? (
                            <div className="spinner"></div>
                        ) : (
                            <>
                                <Upload className="w-8 h-8 mb-2 text-purple-400" />
                                <p className="text-sm text-purple-300">Click to upload PDF</p>
                            </>
                        )}
                    </div>
                    <input
                        type="file"
                        className="hidden"
                        accept=".pdf"
                        onChange={handleFileUpload}
                        disabled={uploading}
                    />
                </label>
            </div>

            {/* Documents List */}
            <div className="glass-card rounded-xl p-6">
                <div className="flex items-center justify-between mb-4">
                    <h3 className="text-lg font-semibold text-white">Indexed Documents</h3>
                    <button
                        onClick={loadDocuments}
                        disabled={loading}
                        className="p-2 text-purple-300 hover:text-white hover:bg-purple-600/30 rounded-lg"
                    >
                        <RefreshCw size={18} className={loading ? 'animate-spin' : ''} />
                    </button>
                </div>

                {documents.length === 0 ? (
                    <div className="text-center py-8">
                        <AlertCircle className="mx-auto text-purple-400 mb-2" size={32} />
                        <p className="text-purple-300">No documents uploaded yet</p>
                        <p className="text-purple-400 text-sm">Upload PDFs to use as sources for thesis generation</p>
                    </div>
                ) : (
                    <div className="overflow-x-auto">
                        <table className="w-full">
                            <thead>
                                <tr className="border-b border-purple-500/20">
                                    <th className="text-left py-3 px-2 text-purple-300 text-sm font-medium">Filename</th>
                                    <th className="text-left py-3 px-2 text-purple-300 text-sm font-medium">Chunks</th>
                                    <th className="text-left py-3 px-2 text-purple-300 text-sm font-medium">Bib ID</th>
                                    <th className="text-right py-3 px-2 text-purple-300 text-sm font-medium">Actions</th>
                                </tr>
                            </thead>
                            <tbody>
                                {documents.map((doc) => (
                                    <tr key={doc.document_id} className="border-b border-purple-500/10 hover:bg-purple-600/10">
                                        <td className="py-3 px-2 text-white text-sm">{doc.filename}</td>
                                        <td className="py-3 px-2 text-purple-300 text-sm">{doc.chunk_count}</td>
                                        <td className="py-3 px-2 text-purple-300 text-sm">{doc.bib_id || '-'}</td>
                                        <td className="py-3 px-2 text-right">
                                            {deleteConfirm === doc.document_id ? (
                                                <div className="flex items-center justify-end gap-2">
                                                    <span className="text-red-300 text-xs">Delete?</span>
                                                    <button
                                                        onClick={() => handleDelete(doc.document_id)}
                                                        className="px-2 py-1 bg-red-600 text-white rounded text-xs"
                                                    >
                                                        Yes
                                                    </button>
                                                    <button
                                                        onClick={() => setDeleteConfirm(null)}
                                                        className="px-2 py-1 bg-purple-600/30 text-purple-300 rounded text-xs"
                                                    >
                                                        No
                                                    </button>
                                                </div>
                                            ) : (
                                                <button
                                                    onClick={() => setDeleteConfirm(doc.document_id)}
                                                    className="p-1.5 text-red-400 hover:bg-red-600/20 rounded"
                                                >
                                                    <Trash2 size={16} />
                                                </button>
                                            )}
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>
        </div>
    );
}
