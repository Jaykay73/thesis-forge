import { X, CheckCircle, AlertTriangle, XCircle } from 'lucide-react';

interface ToastProps {
    message: string;
    type: 'success' | 'error' | 'warning';
    onClose: () => void;
}

export default function Toast({ message, type, onClose }: ToastProps) {
    const icons = {
        success: <CheckCircle className="text-green-400" size={20} />,
        error: <XCircle className="text-red-400" size={20} />,
        warning: <AlertTriangle className="text-yellow-400" size={20} />,
    };

    const colors = {
        success: 'border-green-500/50 bg-green-900/50',
        error: 'border-red-500/50 bg-red-900/50',
        warning: 'border-yellow-500/50 bg-yellow-900/50',
    };

    return (
        <div className={`fixed bottom-6 right-6 flex items-center gap-3 px-4 py-3 rounded-lg border ${colors[type]} backdrop-blur-sm shadow-lg z-50`}>
            {icons[type]}
            <span className="text-white text-sm">{message}</span>
            <button onClick={onClose} className="text-gray-400 hover:text-white ml-2">
                <X size={16} />
            </button>
        </div>
    );
}
