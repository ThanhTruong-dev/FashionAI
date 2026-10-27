import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';

export default function Login() {
    const navigate = useNavigate();
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');

    const handleLogin = async (e) => {
        e.preventDefault();
        setError('');

        try {
            // Gọi API Đăng nhập của Backend
            const response = await fetch('http://localhost:5000/api/auth/login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email, password })
            });

            if (response.ok) {
                const data = await response.json();
                // Backend trả về cục data có chứa tên thật, ta lưu vào localStorage để Header đọc
                localStorage.setItem('userName', data.displayName);
                navigate('/home'); // Chuyển vào trang chủ
            } else {
                setError("Email hoặc mật khẩu không đúng!");
            }
        } catch (err) {
            setError("Không thể kết nối đến máy chủ Backend!");
        }
    };

    return (
        <div className="flex min-h-screen items-center justify-center bg-[#fdfaf9] font-sans px-4">
            <div className="w-full max-w-md bg-white p-8 rounded-xl shadow-sm border border-gray-100">
                <div className="text-center mb-8">
                    <p className="text-xs font-bold text-[#c2185b] uppercase tracking-widest mb-2">Chào mừng trở lại</p>
                    <h2 className="text-3xl font-serif text-gray-900">Đăng nhập FashionAI</h2>
                </div>

                <form onSubmit={handleLogin} className="space-y-5">
                    <div>
                        <label className="block text-sm font-semibold text-gray-700 mb-1">Email</label>
                        <input
                            type="email"
                            value={email}
                            onChange={e => setEmail(e.target.value)}
                            placeholder="Nhập email của bạn"
                            className="w-full px-4 py-3 border border-gray-200 rounded focus:outline-none focus:border-[#c2185b]"
                            required
                        />
                    </div>

                    <div>
                        <label className="block text-sm font-semibold text-gray-700 mb-1">Mật khẩu</label>
                        <input
                            type="password"
                            value={password}
                            onChange={e => setPassword(e.target.value)}
                            placeholder="Nhập mật khẩu"
                            className="w-full px-4 py-3 border border-gray-200 rounded focus:outline-none focus:border-[#c2185b]"
                            required
                        />
                    </div>

                    <button type="submit" className="w-full bg-[#c2185b] hover:bg-[#ad1450] text-white font-bold py-3 rounded transition">
                        Đăng nhập →
          </button>
                </form>

                <p className="text-sm text-center text-gray-600 mt-6">
                    Chưa có tài khoản? <Link to="/register" className="text-gray-900 font-semibold hover:text-[#c2185b]">Đăng ký ngay</Link>
                </p>
            </div>
        </div>
    );
} 