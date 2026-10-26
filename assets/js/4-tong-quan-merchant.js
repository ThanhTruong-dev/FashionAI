// Merchant Dashboard Functionality

document.addEventListener('DOMContentLoaded', function() {
    
    // Sidebar navigation
    const sidebarItems = document.querySelectorAll('.sidebar-item');
    sidebarItems.forEach(item => {
        // Skip items that have links
        if (item.querySelector('a')) {
            return;
        }
        
        item.addEventListener('click', function() {
            // Remove active class from all items
            sidebarItems.forEach(i => i.classList.remove('active'));
            
            // Add active class to clicked item
            this.classList.add('active');
            
            // Get the section name
            const sectionName = this.textContent.trim();
            console.log('Navigate to:', sectionName);
            
            // Here you would typically load different content
            window.showNotification(`Đang chuyển đến: ${sectionName}`);
        });
    });
    
    // Tab switching
    const tabs = document.querySelectorAll('.analytics-tab');
    tabs.forEach(tab => {
        tab.addEventListener('click', function() {
            // Remove active class from all tabs
            tabs.forEach(t => t.classList.remove('active'));
            
            // Add active class to clicked tab
            this.classList.add('active');
            
            const tabName = this.textContent.trim();
            console.log('Switch to tab:', tabName);
            
            // Load different data based on tab
            loadTabData(tabName);
        });
    });
    
    function loadTabData(tabName) {
        window.showNotification(`Đang tải dữ liệu ${tabName}...`);
        
        // Simulate data loading
        setTimeout(() => {
            console.log(`Data loaded for ${tabName}`);
        }, 500);
    }
    
    // Date range selector
    const dateRangeDisplay = document.querySelector('.date-range-display');
    if (dateRangeDisplay) {
        dateRangeDisplay.addEventListener('click', function() {
            const newRange = prompt('Nhập khoảng thời gian (VD: 01/10 - 08/10/2026):');
            if (newRange) {
                this.textContent = newRange + ' »';
                window.showNotification('Đã cập nhật khoảng thời gian');
                refreshDashboard();
            }
        });
    }
    
    // Refresh dashboard data
    function refreshDashboard() {
        console.log('Refreshing dashboard with new date range...');
        
        // Animate stats
        const statValues = document.querySelectorAll('.stat-value');
        statValues.forEach(stat => {
            stat.style.opacity = '0.5';
            setTimeout(() => {
                stat.style.opacity = '1';
            }, 300);
        });
        
        window.showNotification('Dữ liệu đã được cập nhật');
    }
    
    // Build mode button
    const buildModeBtn = document.querySelector('.build-mode-btn');
    if (buildModeBtn) {
        buildModeBtn.addEventListener('click', function() {
            const isEditMode = this.textContent === 'Kết thúc tạo';
            
            if (isEditMode) {
                this.textContent = 'Chỉnh sửa';
                window.showNotification('Đã thoát chế độ chỉnh sửa');
            } else {
                this.textContent = 'Kết thúc tạo';
                window.showNotification('Đã bật chế độ chỉnh sửa');
            }
        });
    }
    
    // Table row interactions
    const tableRows = document.querySelectorAll('.data-table tbody tr');
    tableRows.forEach(row => {
        row.addEventListener('click', function() {
            const productName = this.querySelector('.product-name')?.textContent;
            if (productName) {
                console.log('View details for:', productName);
                window.showNotification(`Đang mở chi tiết: ${productName}`);
            }
        });
    });
    
    // Status badge interactions
    const statusBadges = document.querySelectorAll('.status-badge');
    statusBadges.forEach(badge => {
        badge.addEventListener('click', function(e) {
            e.stopPropagation();
            const status = this.textContent.trim();
            console.log('Status clicked:', status);
        });
    });
    
    // Chart hover effect (simple demonstration)
    const chartCanvas = document.querySelector('.chart-canvas');
    if (chartCanvas) {
        chartCanvas.addEventListener('mousemove', function(e) {
            // Calculate approximate position
            const rect = this.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;
            
            // You could show a tooltip here with data point information
            // This is a simplified version
            console.log('Chart position:', x, y);
        });
    }
    
    // Auto-refresh stats every 30 seconds (simulated)
    let autoRefreshInterval;
    
    function startAutoRefresh() {
        autoRefreshInterval = setInterval(() => {
            console.log('Auto-refreshing stats...');
            updateStatsSimulation();
        }, 30000); // 30 seconds
    }
    
    function stopAutoRefresh() {
        if (autoRefreshInterval) {
            clearInterval(autoRefreshInterval);
        }
    }
    
    function updateStatsSimulation() {
        // Simulate small changes in stats
        const statValues = document.querySelectorAll('.stat-value');
        statValues.forEach(stat => {
            // Add a subtle animation
            stat.style.transform = 'scale(1.05)';
            setTimeout(() => {
                stat.style.transform = 'scale(1)';
            }, 200);
        });
    }
    
    // Export data function
    window.exportDashboardData = function() {
        const data = {
            impressions: 48000,
            clicks: 1440,
            ctr: 3.0,
            revenue: 28800000,
            dateRange: '01/10 - 08/10/2026',
            products: [
                { name: 'Sơ-mi Cotton Essential', impressions: 18000, clicks: 600, ctr: 3.33 },
                { name: 'Quần Tailored Straight', impressions: 14000, clicks: 420, ctr: 3.00 },
                { name: 'Blazer Linen Sand', impressions: 10000, clicks: 280, ctr: 2.80 },
                { name: 'Loafer Classic', impressions: 6000, clicks: 140, ctr: 2.33 }
            ]
        };
        
        console.log('Exporting data:', data);
        window.showNotification('Dữ liệu đã được xuất');
        
        // In a real app, this would trigger a CSV/Excel download
        return data;
    };
    
    // Initialize
    console.log('Merchant dashboard loaded');
    // startAutoRefresh(); // Uncomment to enable auto-refresh
    
    // Cleanup on page unload
    window.addEventListener('beforeunload', function() {
        stopAutoRefresh();
    });
    
    // Keyboard shortcuts
    document.addEventListener('keydown', function(e) {
        // Press 'R' to refresh
        if (e.key === 'r' && !e.ctrlKey && !e.metaKey) {
            refreshDashboard();
        }
        
        // Press 'E' to export
        if (e.key === 'e' && !e.ctrlKey && !e.metaKey) {
            window.exportDashboardData();
        }
    });
});
