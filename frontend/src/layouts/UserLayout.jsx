import { Outlet } from 'react-router-dom';
import Navbar from '../components/Navbar';
import Footer from '../components/Footer';
import './UserLayout.css';

export default function UserLayout() {
  return (
    <div className="user-layout">
      <a className="skip-link" href="#page-content">Đến nội dung chính</a>
      <Navbar />
      <main id="page-content" className="user-layout__content" tabIndex={-1}>
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}
