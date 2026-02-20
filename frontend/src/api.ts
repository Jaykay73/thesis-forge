/**
 * ThesisForge API Client
 * Handles all API communication with the backend
 */

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

interface ApiResponse<T> {
    data?: T;
    error?: string;
}

class ThesisForgeAPI {
    private baseUrl: string;

    constructor(baseUrl: string = API_BASE_URL) {
        this.baseUrl = baseUrl;
    }

    private async request<T>(
        endpoint: string,
        options: RequestInit = {}
    ): Promise<ApiResponse<T>> {
        try {
            const url = `${this.baseUrl}${endpoint}`;
            console.log(`[API] ${options.method || 'GET'} ${url}`);

            const response = await fetch(url, {
                ...options,
                headers: {
                    'Content-Type': 'application/json',
                    ...options.headers,
                },
            });

            const data = await response.json();
            console.log('[API] Response:', data);

            if (!response.ok) {
                return { error: data.detail || `Error: ${response.status}` };
            }

            return { data };
        } catch (error) {
            console.error('[API] Error:', error);
            return { error: error instanceof Error ? error.message : 'Network error' };
        }
    }

    // Health & Status
    async getHealth() {
        return this.request<{ status: string }>('/health');
    }

    async getSystemInfo() {
        return this.request<{
            name: string;
            version: string;
            status: string;
            description: string;
            config: Record<string, unknown>;
            endpoints: Record<string, string>;
        }>('/');
    }

    // Thesis Generation
    async generateThesis(params: {
        chapter: number;
        topic: string;
        word_count?: number;
        sections?: string[];
        style?: string;
        additional_context?: string;
        force_approve_plagiarism?: boolean;
    }) {
        return this.request('/thesis/generate', {
            method: 'POST',
            body: JSON.stringify(params),
        });
    }

    async verifyText(text: string, source_chunk_ids?: string[]) {
        return this.request('/thesis/verify', {
            method: 'POST',
            body: JSON.stringify({ text, source_chunk_ids }),
        });
    }

    async getThesisTemplate() {
        return this.request('/thesis/template');
    }

    async getChapterTemplate(chapter: number) {
        return this.request(`/thesis/template/${chapter}`);
    }

    async getArtifacts(taskId: string) {
        return this.request(`/thesis/artifacts/${taskId}`);
    }

    // Documents
    async uploadDocument(file: File, metadata?: {
        bib_id?: string;
        title?: string;
        authors?: string;
        year?: number;
        venue?: string;
        doi?: string;
    }) {
        const formData = new FormData();
        formData.append('file', file);

        if (metadata) {
            Object.entries(metadata).forEach(([key, value]) => {
                if (value !== undefined) {
                    formData.append(key, String(value));
                }
            });
        }

        try {
            const response = await fetch(`${this.baseUrl}/documents/upload`, {
                method: 'POST',
                body: formData,
            });
            const data = await response.json();
            if (!response.ok) {
                return { error: data.detail || 'Upload failed' };
            }
            return { data };
        } catch (error) {
            return { error: error instanceof Error ? error.message : 'Upload error' };
        }
    }

    async listDocuments() {
        return this.request<{ count: number; documents: unknown[] }>('/documents/list');
    }

    async getDocumentStats() {
        return this.request('/documents/stats');
    }

    async deleteDocument(documentId: string) {
        return this.request(`/documents/${documentId}`, {
            method: 'DELETE',
        });
    }

    // Bibliography
    async listBibliography(params?: { search?: string; verified_only?: boolean }) {
        const query = new URLSearchParams();
        if (params?.search) query.append('search', params.search);
        if (params?.verified_only) query.append('verified_only', 'true');

        const queryStr = query.toString();
        return this.request(`/bibliography${queryStr ? `?${queryStr}` : ''}`);
    }

    async createBibEntry(entry: {
        bib_id: string;
        title: string;
        authors: string[];
        year: number;
        venue?: string;
        doi?: string;
        abstract?: string;
        verified?: boolean;
    }) {
        return this.request('/bibliography', {
            method: 'POST',
            body: JSON.stringify(entry),
        });
    }

    async getBibEntry(bibId: string) {
        return this.request(`/bibliography/${bibId}`);
    }

    async verifyBibEntry(bibId: string) {
        return this.request(`/bibliography/${bibId}/verify`, {
            method: 'POST',
        });
    }

    async deleteBibEntry(bibId: string) {
        return this.request(`/bibliography/${bibId}`, {
            method: 'DELETE',
        });
    }

    async exportBibtex() {
        return this.request<{ format: string; count: number; content: string }>('/bibliography/export/bibtex');
    }

    async exportApa() {
        return this.request<{ format: string; count: number; entries: string[] }>('/bibliography/export/apa');
    }
}

export const api = new ThesisForgeAPI();
export default api;
