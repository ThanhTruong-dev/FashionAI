import { BrowserRouter, Routes, Route } from 'react-router-dom';
import './App.css';
import UserLayout from './layouts/UserLayout';
import Home from './pages/user/Home';
import NotFound from './pages/NotFound';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<UserLayout />}>
          <Route index element={<Home />} />
          {/* Thêm các trang user khác ở đây để dùng chung layout. */}
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
