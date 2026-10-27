import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';

export default function Register() {
    const navigate = useNavigate();
    const [formData, setFormData] = useState({
        displayName: '',
        username: '',
        email: '',
        password: '',
        confirmPassword: '',
        role: 'SHOPPER', // Mặc định là Người mua
        agreeTerms: false
    });

    const [error, setError] = useState('');

    const handleChange = (e) => {
        const { name, value, type, checked } = e.target;
        setFormData({
            ...formData,
            [name]: type === 'checkbox' ? checked : value
        });
    };

    const handleRegister = (e) => {
        e.preventDefault();
        setError('');

        // Kiểm tra khớp mật khẩu
        if (formData.password !== formData.confirmPassword) {
            setError('Mật khẩu xác nhận không khớp!');
            return;
        }

        // Kiểm tra độ dài mật khẩu tối thiểu
        if (formData.password.length < 8) {
            setError('Mật khẩu phải có tối thiểu 8 ký tự!');
            return;
        }

        // Lưu thông tin tạm vào trình duyệt
        localStorage.setItem('userRole', formData.role);
        localStorage.setItem('userName', formData.displayName);

        // Chuyển hướng trực tiếp không cần Backend
        if (formData.role === 'MERCHANT') {
            navigate('/vendor/dashboard'); // Chuyển sang Studio Nhà Bán Hàng
        } else {
            navigate('/home'); // Chuyển sang trang chủ người mua
        }
    };

    return (
        <div className="min-h-screen flex flex-col md:flex-row bg-white font-sans">
            {/* CỘT TRÁI: Hình ảnh và Khẩu hiệu */}
            <div className="md:w-1/2 bg-[#fdfaf9] p-10 flex flex-col justify-center border-r border-gray-100 hidden md:flex">
                <div className="max-w-md mx-auto">
                    <p className="text-xs font-bold text-[#c2185b] uppercase tracking-widest mb-4">
                        Cảm hứng mới cho phong cách riêng
                    </p>
                    <h1 className="text-4xl lg:text-5xl font-serif text-gray-900 leading-tight mb-4">
                        Phong cách của bạn. Cảm hứng mỗi ngày.
                    </h1>
                    <p className="text-gray-600 mb-8">
                        Khám phá outfit, kết nối cộng đồng và tìm những gợi ý phù hợp cùng AI.
                    </p>
                    <div className="w-full h-[400px] bg-gray-200 rounded-lg overflow-hidden relative">
                        <img
                            src="https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?ixlib=rb-4.0.3&auto=format&fit=crop&w=800&q=80"
                            alt="Fashion Girls"
                            className="object-cover w-full h-full"
                        />
                    </div>
                </div>
            </div>

            {/* CỘT PHẢI: Form Đăng ký */}
            <div className="md:w-1/2 w-full p-8 md:p-16 flex flex-col justify-center bg-white">
                <div className="max-w-md mx-auto w-full">
                    <p className="text-xs font-bold text-[#c2185b] uppercase tracking-widest mb-2">Bắt đầu cùng FashionAI</p>
                    <h2 className="text-3xl font-serif text-gray-900 mb-2">Tạo tài khoản của bạn</h2>
                    <p className="text-gray-500 text-sm mb-8">Khám phá, chia sẻ và định hình phong cách cá nhân.</p>

                    {error && <div className="bg-red-50 text-red-600 p-3 rounded mb-4 text-sm">{error}</div>}

                    <form onSubmit={handleRegister} className="space-y-5">
                        <div className="flex flex-col md:flex-row gap-4">
                            <div className="w-full">
                                <label className="block text-sm font-semibold text-gray-700 mb-1">Tên hiển thị</label>
                                <input type="text" name="displayName" placeholder="Minh Anh"
                                    value={formData.displayName} onChange={handleChange} required
                                    className="w-full px-4 py-2 border border-gray-200 rounded focus:outline-none focus:border-[#c2185b]" />
                            </div>
                            <div className="w-full">
                                <label className="block text-sm font-semibold text-gray-700 mb-1">Tên người dùng</label>
                                <input type="text" name="username" placeholder="minhanh.style"
                                    value={formData.username} onChange={handleChange} required
                                    className="w-full px-4 py-2 border border-gray-200 rounded focus:outline-none focus:border-[#c2185b]" />
                            </div>
                        </div>

                        <div>
                            <label className="block text-sm font-semibold text-gray-700 mb-1">Email</label>
                            <input type="email" name="email" placeholder="Nhập email của bạn"
                                value={formData.email} onChange={handleChange} required
                                className="w-full px-4 py-2 border border-gray-200 rounded focus:outline-none focus:border-[#c2185b]" />
                        </div>

                        <div className="flex flex-col md:flex-row gap-4">
                            <div className="w-full">
                                <label className="block text-sm font-semibold text-gray-700 mb-1">Mật khẩu</label>
                                <input type="password" name="password" placeholder="Tạo mật khẩu"
                                    value={formData.password} onChange={handleChange} required
                                    className="w-full px-4 py-2 border border-gray-200 rounded focus:outline-none focus:border-[#c2185b]" />
                            </div>
                            <div className="w-full">
                                <label className="block text-sm font-semibold text-gray-700 mb-1">Xác nhận mật khẩu</label>
                                <input type="password" name="confirmPassword" placeholder="Nhập lại mật khẩu"
                                    value={formData.confirmPassword} onChange={handleChange} required
                                    className="w-full px-4 py-2 border border-gray-200 rounded focus:outline-none focus:border-[#c2185b]" />
                            </div>
                        </div>
                        <p className="text-xs text-gray-400">Tối thiểu 8 ký tự, bao gồm chữ hoa, chữ thường và số.</p>

                        <div className="pt-2">
                            <label className="block text-sm font-semibold text-gray-700 mb-2">Bạn tham gia với vai trò nào?</label>
                            <div className="flex gap-4">
                                <label className={`flex items-center px-4 py-2 border rounded cursor-pointer text-sm ${formData.role === 'SHOPPER' ? 'border-[#c2185b] bg-pink-50 text-[#c2185b]' : 'border-gray-200 text-gray-600'}`}>
                                    <input type="radio" name="role" value="SHOPPER" className="hidden"
                                        checked={formData.role === 'SHOPPER'} onChange={handleChange} />
                                    <span className={`w-3 h-3 rounded-full mr-2 ${formData.role === 'SHOPPER' ? 'bg-[#c2185b]' : 'bg-gray-300'}`}></span>
                                    Người mua sắm / Nhà sáng tạo
                                </label>

                                <label className={`flex items-center px-4 py-2 border rounded cursor-pointer text-sm ${formData.role === 'MERCHANT' ? 'border-[#c2185b] bg-pink-50 text-[#c2185b]' : 'border-gray-200 text-gray-600'}`}>
                                    <input type="radio" name="role" value="MERCHANT" className="hidden"
                                        checked={formData.role === 'MERCHANT'} onChange={handleChange} />
                                    <span className={`w-3 h-3 rounded-full mr-2 ${formData.role === 'MERCHANT' ? 'bg-[#c2185b]' : 'bg-gray-300'}`}></span>
                                    Nhà bán hàng
                                </label>
                            </div>
                        </div>

                        <div className="flex items-start mt-4">
                            <input type="checkbox" name="agreeTerms" checked={formData.agreeTerms} onChange={handleChange}
                                className="mt-1 mr-2 cursor-pointer" required />
                            <label className="text-sm text-gray-600 cursor-pointer">
                                Tôi đồng ý với Điều khoản sử dụng và Chính sách quyền riêng tư.
                            </label>
                        </div>

                        <button type="submit"
                            className="w-full bg-[#c2185b] hover:bg-[#ad1450] text-white font-bold py-3 px-6 rounded shadow mt-6 transition duration-200 cursor-pointer">
                            Tạo tài khoản →
                        </button>

                        <p className="text-sm text-gray-700 font-medium mt-4 text-center">
                            Đã có tài khoản? <Link to="/" className="text-gray-900 hover:text-[#c2185b] underline">Đăng nhập</Link>
                        </p>
                    </form>
                </div>
            </div>
        </div>
    );
}