import { useState, useEffect, useCallback } from 'react';
import { Plus, Trash2, RefreshCw, CheckCircle, XCircle, Download, Search } from 'lucide-react';
import api from '../api';

interface BibliographyManagerProps {
    showToast: (message: string, type: 'success' | 'error' | 'warning') => void;
}

interface BibEntry {
    bib_id: string;
    title: string;
    authors: string[];
    year: number;
    venue?: string;
    doi?: string;
    verified: boolean;
}

export default function BibliographyManager({ showToast }: BibliographyManagerProps) {
    const [entries, setEntries] = useState<BibEntry[]>([]);
    const [loading, setLoading] = useState(false);
    const [search, setSearch] = useState('');
    const [showForm, setShowForm] = useState(false);
    const [form, setForm] = useState({
        bib_id: '',
        title: '',
        authors: '',
        year: new Date().getFullYear(),
        venue: '',
        doi: '',
    });

    const loadEntries = useCallback(async () => {
        setLoading(true);
        const result = await api.listBibliography({ search: search || undefined });
        if (result.data) {
            setEntries((result.data as { entries: BibEntry[] }).entries || []);
        }
        if (result.error) {
            showToast(result.error, 'error');
        }
        setLoading(false);
    }, [search, showToast]);

    useEffect(() => {
        loadEntries();
    }, [loadEntries]);

    async function handleCreate(e: React.FormEvent) {
        e.preventDefault();

        if (!form.bib_id || !form.title || !form.authors) {
            showToast('Please fill required fields', 'warning');
            return;
        }

        const result = await api.createBibEntry({
            bib_id: form.bib_id,
            title: form.title,
            authors: form.authors.split(',').map(a => a.trim()),
            year: form.year,
            venue: form.venue || undefined,
            doi: form.doi || undefined,
        });

        if (result.error) {
            showToast(result.error, 'error');
        } else {
            showToast('Entry created!', 'success');
            setForm({ bib_id: '', title: '', authors: '', year: new Date().getFullYear(), venue: '', doi: '' });
            setShowForm(false);
            loadEntries();
        }
    }

    async function handleVerify(bibId: string) {
        const result = await api.verifyBibEntry(bibId);
        if (result.error) {
            showToast(result.error, 'error');
        } else {
            showToast('Entry verified!', 'success');
            loadEntries();
        }
    }

    async function handleDelete(bibId: string) {
        const result = await api.deleteBibEntry(bibId);
        if (result.error) {
            showToast(result.error, 'error');
        } else {
            showToast('Entry deleted', 'success');
            loadEntries();
        }
    }

    async function handleExport(format: 'bibtex' | 'apa') {
        const result = format === 'bibtex'
            ? await api.exportBibtex()
            : await api.exportApa();

        if (result.error) {
            showToast(result.error, 'error');
            return;
        }

        const content = format === 'bibtex'
            ? (result.data as { content: string }).content
            : (result.data as { entries: string[] }).entries.join('\n\n');

        const blob = new Blob([content], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `bibliography.${format === 'bibtex' ? 'bib' : 'txt'}`;
        a.click();
        URL.revokeObjectURL(url);
        showToast(`Exported as ${format.toUpperCase()}`, 'success');
    }

    return (
        <div className="space-y-6">
            {/* Header */}
            <div className="glass-card rounded-xl p-6">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                    <h2 className="text-xl font-bold text-white">Bibliography Manager</h2>
                    <div className="flex items-center gap-2">
                        <button
                            onClick={() => handleExport('bibtex')}
                            className="flex items-center gap-2 px-3 py-2 bg-purple-600/30 text-purple-300 rounded-lg hover:bg-purple-600/50 text-sm"
                        >
                            <Download size={16} />
                            BibTeX
                        </button>
                        <button
                            onClick={() => handleExport('apa')}
                            className="flex items-center gap-2 px-3 py-2 bg-purple-600/30 text-purple-300 rounded-lg hover:bg-purple-600/50 text-sm"
                        >
                            <Download size={16} />
                            APA
                        </button>
                        <button
                            onClick={() => setShowForm(!showForm)}
                            className="flex items-center gap-2 px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700"
                        >
                            <Plus size={18} />
                            Add Entry
                        </button>
                    </div>
                </div>

                {/* Search */}
                <div className="mt-4 relative">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-purple-400" size={18} />
                    <input
                        type="text"
                        placeholder="Search bibliography..."
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        className="w-full pl-10 pr-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                    />
                </div>
            </div>

            {/* Add Form */}
            {showForm && (
                <div className="glass-card rounded-xl p-6">
                    <h3 className="text-lg font-semibold text-white mb-4">Add New Entry</h3>
                    <form onSubmit={handleCreate} className="space-y-4">
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                            <input
                                type="text"
                                placeholder="Bib ID (e.g., smith2024) *"
                                value={form.bib_id}
                                onChange={(e) => setForm(prev => ({ ...prev, bib_id: e.target.value }))}
                                className="px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                            />
                            <input
                                type="number"
                                placeholder="Year *"
                                value={form.year}
                                onChange={(e) => setForm(prev => ({ ...prev, year: parseInt(e.target.value) || 2024 }))}
                                className="px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                            />
                        </div>
                        <input
                            type="text"
                            placeholder="Title *"
                            value={form.title}
                            onChange={(e) => setForm(prev => ({ ...prev, title: e.target.value }))}
                            className="w-full px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                        />
                        <input
                            type="text"
                            placeholder="Authors (comma-separated) *"
                            value={form.authors}
                            onChange={(e) => setForm(prev => ({ ...prev, authors: e.target.value }))}
                            className="w-full px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                        />
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                            <input
                                type="text"
                                placeholder="Venue/Journal"
                                value={form.venue}
                                onChange={(e) => setForm(prev => ({ ...prev, venue: e.target.value }))}
                                className="px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                            />
                            <input
                                type="text"
                                placeholder="DOI"
                                value={form.doi}
                                onChange={(e) => setForm(prev => ({ ...prev, doi: e.target.value }))}
                                className="px-4 py-2 bg-purple-900/50 border border-purple-500/30 rounded-lg text-white placeholder-purple-400/50 focus:border-purple-500 focus:outline-none"
                            />
                        </div>
                        <div className="flex gap-2">
                            <button
                                type="submit"
                                className="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700"
                            >
                                Create Entry
                            </button>
                            <button
                                type="button"
                                onClick={() => setShowForm(false)}
                                className="px-4 py-2 bg-purple-600/30 text-purple-300 rounded-lg hover:bg-purple-600/50"
                            >
                                Cancel
                            </button>
                        </div>
                    </form>
                </div>
            )}

            {/* Entries List */}
            <div className="glass-card rounded-xl p-6">
                <div className="flex items-center justify-between mb-4">
                    <h3 className="text-lg font-semibold text-white">Entries ({entries.length})</h3>
                    <button
                        onClick={loadEntries}
                        disabled={loading}
                        className="p-2 text-purple-300 hover:text-white hover:bg-purple-600/30 rounded-lg"
                    >
                        <RefreshCw size={18} className={loading ? 'animate-spin' : ''} />
                    </button>
                </div>

                {entries.length === 0 ? (
                    <p className="text-purple-300 text-center py-8">No bibliography entries</p>
                ) : (
                    <div className="space-y-3">
                        {entries.map((entry) => (
                            <div key={entry.bib_id} className="p-4 bg-purple-900/30 rounded-lg">
                                <div className="flex items-start justify-between gap-4">
                                    <div className="flex-1">
                                        <div className="flex items-center gap-2 mb-1">
                                            <span className="font-mono text-purple-400 text-sm">[{entry.bib_id}]</span>
                                            {entry.verified ? (
                                                <span className="badge-verified px-2 py-0.5 rounded text-xs flex items-center gap-1">
                                                    <CheckCircle size={12} /> Verified
                                                </span>
                                            ) : (
                                                <span className="bg-gray-600 px-2 py-0.5 rounded text-xs text-gray-300">Unverified</span>
                                            )}
                                        </div>
                                        <p className="text-white font-medium">{entry.title}</p>
                                        <p className="text-purple-300 text-sm">
                                            {entry.authors.join(', ')} ({entry.year})
                                        </p>
                                        {entry.venue && <p className="text-purple-400 text-sm italic">{entry.venue}</p>}
                                    </div>
                                    <div className="flex items-center gap-1">
                                        {!entry.verified && (
                                            <button
                                                onClick={() => handleVerify(entry.bib_id)}
                                                className="p-1.5 text-green-400 hover:bg-green-600/20 rounded"
                                                title="Verify"
                                            >
                                                <CheckCircle size={16} />
                                            </button>
                                        )}
                                        <button
                                            onClick={() => handleDelete(entry.bib_id)}
                                            className="p-1.5 text-red-400 hover:bg-red-600/20 rounded"
                                            title="Delete"
                                        >
                                            <Trash2 size={16} />
                                        </button>
                                    </div>
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}
