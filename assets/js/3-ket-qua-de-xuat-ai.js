// Results Page Functionality

document.addEventListener('DOMContentLoaded', function() {
    
    // Save outfit buttons
    const saveButtons = document.querySelectorAll('.btn-save-outfit');
    saveButtons.forEach(btn => {
        btn.addEventListener('click', function(e) {
            e.preventDefault();
            const isChecked = btn.querySelector('span').textContent === '☑';
            
            if (isChecked) {
                btn.querySelector('span').textContent = '☐';
                btn.style.background = 'white';
                btn.style.color = 'inherit';
                window.showNotification('Đã bỏ lưu outfit', 'error');
            } else {
                btn.querySelector('span').textContent = '☑';
                btn.style.background = '#f3f0ff';
                btn.style.color = '#8b5cf6';
                window.showNotification('Đã lưu outfit thành công!');
            }
        });
    });
    
    // View products buttons
    const viewProductsButtons = document.querySelectorAll('.btn-view-products');
    viewProductsButtons.forEach(btn => {
        btn.addEventListener('click', function(e) {
            e.preventDefault();
            window.showNotification('Đang chuyển đến trang sản phẩm...');
            
            // Simulate navigation
            setTimeout(() => {
                // window.location.href = 'products.html';
                console.log('Navigate to products page');
            }, 1000);
        });
    });
    
    // Product links
    const productLinks = document.querySelectorAll('.view-products-link');
    productLinks.forEach(link => {
        link.addEventListener('click', function(e) {
            e.preventDefault();
            const productName = this.closest('.product-item').querySelector('.product-name').textContent;
            window.showNotification(`Đang mở ${productName}...`);
        });
    });
    
    // Regenerate button
    const regenerateBtn = document.querySelector('.regenerate-btn');
    if (regenerateBtn) {
        regenerateBtn.addEventListener('click', function(e) {
            e.preventDefault();
            
            if (confirm('Bạn có muốn tạo lại gợi ý? Điều này sẽ sử dụng thêm lượt AI.')) {
                regenerateBtn.disabled = true;
                regenerateBtn.innerHTML = '<span>⏳</span> Đang tạo lại...';
                
                // Simulate regeneration
                setTimeout(() => {
                    regenerateBtn.disabled = false;
                    regenerateBtn.innerHTML = '<span>🔄</span> Điều chỉnh thêm lại';
                    window.showNotification('Đã tạo lại gợi ý mới!');
                    
                    // Scroll to top
                    window.scrollTo({ top: 0, behavior: 'smooth' });
                }, 2000);
            }
        });
    }
    
    // Feedback button
    const feedbackBtn = document.querySelector('.btn-feedback');
    if (feedbackBtn) {
        feedbackBtn.addEventListener('click', function(e) {
            e.preventDefault();
            
            const feedback = prompt('Vui lòng nhập ý kiến của bạn:');
            if (feedback) {
                window.showNotification('Cảm ơn bạn đã gửi phản hồi!');
                console.log('Feedback:', feedback);
            }
        });
    }
    
    // Try again button
    const tryAgainBtn = document.querySelector('.btn-try-again');
    if (tryAgainBtn) {
        tryAgainBtn.addEventListener('click', function(e) {
            e.preventDefault();
            
            if (confirm('Bạn có muốn quay lại trang AI Stylist để tạo gợi ý mới?')) {
                window.location.href = '2-ai-stylist.html';
            }
        });
    }
    
    // Hover effect for outfit cards
    const outfitCards = document.querySelectorAll('.outfit-card');
    outfitCards.forEach(card => {
        card.addEventListener('mouseenter', function() {
            this.style.borderColor = '#8b5cf6';
        });
        
        card.addEventListener('mouseleave', function() {
            this.style.borderColor = 'transparent';
        });
    });
    
    // Update AI credits count
    function updateCreditsDisplay(creditsUsed) {
        const currentCredits = 12; // Starting credits
        const remainingCredits = currentCredits - creditsUsed;
        
        const creditsBadge = document.querySelector('.credits-badge');
        if (creditsBadge) {
            creditsBadge.innerHTML = `<span>🔥</span> ${remainingCredits} lượt còn lại`;
        }
        
        // Update header credits
        const headerCredits = document.querySelector('.btn-secondary');
        if (headerCredits) {
            headerCredits.innerHTML = `<span class="icon">✦</span> ${remainingCredits} lượt AI`;
        }
    }
    
    // Initialize with 1 credit used (3 outfits generated)
    updateCreditsDisplay(1);
    
    // Track analytics
    console.log('Results page loaded');
    console.log('3 outfits displayed');
    console.log('Total budget range: 897,000đ - 1,197,000đ');
});
