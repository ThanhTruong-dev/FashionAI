import React, { createContext, useState, useContext } from 'react';

// 1. Tạo Context
const AiQuotaContext = createContext();

// 2. Tạo Provider Component (Đây chính là phần bị thiếu gây ra lỗi)
export const AiQuotaProvider = ({ children }) => {
    // Khởi tạo số lượt AI mặc định là 12 (theo yêu cầu đồ án của bạn)
    const [quota, setQuota] = useState(12);

    // Hàm để trừ lượt AI khi sử dụng
    const useQuota = () => {
        if (quota > 0) {
            setQuota(prev => prev - 1);
            return true; // Trừ thành công
        }
        return false; // Hết lượt
    };

    // Hàm để thêm lượt AI (dùng cho tính năng Nâng cấp VIP)
    const addQuota = (amount) => {
        setQuota(prev => prev + amount);
    };

    // Giá trị sẽ được truyền xuống các component con
    const value = {
        quota,
        useQuota,
        addQuota
    };

    return (
        <AiQuotaContext.Provider value={value}>
            {children}
        </AiQuotaContext.Provider>
    );
};

// 3. Tạo một Custom Hook để dễ dàng lấy dữ liệu từ Context ở bất kỳ đâu
export const useAiQuota = () => {
    const context = useContext(AiQuotaContext);
    if (!context) {
        throw new Error('useAiQuota phải được sử dụng bên trong AiQuotaProvider');
    }
    return context;
};