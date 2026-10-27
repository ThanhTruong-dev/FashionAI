import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App';
import './index.css';

// Import Provider từ file bạn vừa tạo
import { AiQuotaProvider } from './contexts/AiQuotaContext';

ReactDOM.createRoot(document.getElementById('root')).render(
    <React.StrictMode>
        <BrowserRouter>
            {/* Bọc toàn bộ App bằng AiQuotaProvider */}
            <AiQuotaProvider>
                <App />
            </AiQuotaProvider>
        </BrowserRouter>
    </React.StrictMode>
);