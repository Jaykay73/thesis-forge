import { useState, useEffect, ReactNode } from 'react';
import {
  LayoutDashboard,
  FileText,
  FolderOpen,
  BookOpen,
  Database,
  Menu,
  X
} from 'lucide-react';
import Dashboard from './components/Dashboard';
import ThesisGenerator from './components/ThesisGenerator';
import DocumentManager from './components/DocumentManager';
import BibliographyManager from './components/BibliographyManager';
import ArtifactsViewer from './components/ArtifactsViewer';
import Toast from './components/Toast';
import './index.css';

type TabKey = 'dashboard' | 'thesis' | 'documents' | 'bibliography' | 'artifacts';

interface Tab {
  key: TabKey;
  label: string;
  icon: ReactNode;
  component: ReactNode;
}

function App() {
  const [activeTab, setActiveTab] = useState<TabKey>('dashboard');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [toast, setToast] = useState<{ message: string; type: 'success' | 'error' | 'warning' } | null>(null);

  const tabs: Tab[] = [
    { key: 'dashboard', label: 'Dashboard', icon: <LayoutDashboard size={20} />, component: <Dashboard showToast={showToast} /> },
    { key: 'thesis', label: 'Generate Thesis', icon: <FileText size={20} />, component: <ThesisGenerator showToast={showToast} /> },
    { key: 'documents', label: 'Documents', icon: <FolderOpen size={20} />, component: <DocumentManager showToast={showToast} /> },
    { key: 'bibliography', label: 'Bibliography', icon: <BookOpen size={20} />, component: <BibliographyManager showToast={showToast} /> },
    { key: 'artifacts', label: 'Artifacts', icon: <Database size={20} />, component: <ArtifactsViewer showToast={showToast} /> },
  ];

  function showToast(message: string, type: 'success' | 'error' | 'warning' = 'success') {
    setToast({ message, type });
  }

  useEffect(() => {
    if (toast) {
      const timer = setTimeout(() => setToast(null), 4000);
      return () => clearTimeout(timer);
    }
  }, [toast]);

  const activeComponent = tabs.find(t => t.key === activeTab)?.component;

  return (
    <div className="min-h-screen flex flex-col">
      {/* Header */}
      <header className="glass-card border-b border-purple-500/20 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-gradient-to-br from-purple-500 to-purple-700 rounded-lg flex items-center justify-center">
              <FileText className="text-white" size={24} />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">ThesisForge</h1>
              <p className="text-purple-300 text-xs">Multi-Agent Thesis Writing System</p>
            </div>
          </div>

          {/* Mobile menu button */}
          <button
            className="md:hidden text-white p-2"
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          >
            {mobileMenuOpen ? <X size={24} /> : <Menu size={24} />}
          </button>

          {/* Desktop navigation */}
          <nav className="hidden md:flex gap-1">
            {tabs.map(tab => (
              <button
                key={tab.key}
                onClick={() => setActiveTab(tab.key)}
                className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-all ${activeTab === tab.key
                    ? 'bg-purple-600 text-white'
                    : 'text-purple-300 hover:bg-purple-600/30 hover:text-white'
                  }`}
              >
                {tab.icon}
                <span className="text-sm font-medium">{tab.label}</span>
              </button>
            ))}
          </nav>
        </div>

        {/* Mobile navigation */}
        {mobileMenuOpen && (
          <nav className="md:hidden mt-4 flex flex-col gap-1">
            {tabs.map(tab => (
              <button
                key={tab.key}
                onClick={() => {
                  setActiveTab(tab.key);
                  setMobileMenuOpen(false);
                }}
                className={`flex items-center gap-2 px-4 py-3 rounded-lg transition-all ${activeTab === tab.key
                    ? 'bg-purple-600 text-white'
                    : 'text-purple-300 hover:bg-purple-600/30'
                  }`}
              >
                {tab.icon}
                <span className="font-medium">{tab.label}</span>
              </button>
            ))}
          </nav>
        )}
      </header>

      {/* Main content */}
      <main className="flex-1 p-6">
        <div className="max-w-7xl mx-auto">
          {activeComponent}
        </div>
      </main>

      {/* Toast notifications */}
      {toast && (
        <Toast
          message={toast.message}
          type={toast.type}
          onClose={() => setToast(null)}
        />
      )}
    </div>
  );
}

export default App;
