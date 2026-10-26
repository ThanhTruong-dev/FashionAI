// Fashion Profile Form Functionality

document.addEventListener('DOMContentLoaded', function() {
    
    // Handle style tag selection (max 3)
    const styleTags = document.querySelectorAll('.tag-checkbox');
    let selectedCount = 0; // Start with 0 selected
    
    styleTags.forEach(tag => {
        tag.addEventListener('click', function(e) {
            e.preventDefault();
            const checkbox = this.querySelector('input[type="checkbox"]');
            const span = this.querySelector('span');
            const isChecked = checkbox.checked;
            const styleName = checkbox.dataset.style;
            
            if (!isChecked && selectedCount >= 3) {
                window.showNotification('Bạn chỉ có thể chọn tối đa 3 phong cách!', 'error');
                return;
            }
            
            if (!isChecked) {
                checkbox.checked = true;
                this.classList.add('checked');
                span.textContent = '✓ ' + span.textContent.replace('○ ', '');
                selectedCount++;
            } else {
                checkbox.checked = false;
                this.classList.remove('checked');
                span.textContent = '○ ' + span.textContent.replace('✓ ', '');
                selectedCount--;
            }
            
            // Update style count display
            const styleCountDisplay = document.getElementById('style-count');
            if (styleCountDisplay) {
                styleCountDisplay.textContent = `(${selectedCount}/3 đã chọn)`;
            }
            
            updateProfileCard();
        });
    });
    
    // Handle occasion checkboxes
    const occasionCheckboxes = document.querySelectorAll('.checkbox-item');
    
    occasionCheckboxes.forEach(item => {
        item.addEventListener('click', function(e) {
            e.preventDefault();
            const checkbox = this.querySelector('input[type="checkbox"]');
            const span = this.querySelector('span');
            const occasionName = checkbox.dataset.occasion;
            
            checkbox.checked = !checkbox.checked;
            
            if (checkbox.checked) {
                this.classList.add('checked');
                span.textContent = '☑' + span.textContent.substring(1);
            } else {
                this.classList.remove('checked');
                span.textContent = '☐' + span.textContent.substring(1);
            }
            
            updateProfileCard();
        });
    });
    
    // Handle height and weight input changes
    const heightInput = document.getElementById('height-input');
    const weightInput = document.getElementById('weight-input');
    
    if (heightInput && weightInput) {
        heightInput.addEventListener('input', function() {
            updateSizeCode();
            updateProfileCard();
        });
        weightInput.addEventListener('input', function() {
            updateSizeCode();
            updateProfileCard();
        });
    }
    
    // Update size code based on height and weight
    function updateSizeCode() {
        const height = heightInput ? heightInput.value : '';
        const weight = weightInput ? weightInput.value : '';
        const sizeCodeHint = document.getElementById('size-code-hint');
        
        if (height && weight && sizeCodeHint) {
            // Simple size code calculation (example logic)
            let sizeCode = 'tm';
            if (height >= 155 && height <= 165) {
                sizeCode += '60';
            } else if (height > 165 && height <= 175) {
                sizeCode += '70';
            } else {
                sizeCode += '80';
            }
            sizeCodeHint.textContent = `Mã gốc: ${sizeCode}`;
        } else if (sizeCodeHint) {
            sizeCodeHint.textContent = 'Mã gốc: --';
        }
    }
    
    // Handle budget input changes
    const budgetInputs = document.querySelectorAll('.budget-input');
    budgetInputs.forEach(input => {
        input.addEventListener('input', function(e) {
            // Remove all non-numeric characters
            let value = e.target.value.replace(/[^\d]/g, '');
            
            // Format with thousand separators
            if (value) {
                e.target.value = parseInt(value).toLocaleString('vi-VN');
            }
            
            updateProfileCard();
        });
        
        // Handle blur to ensure formatting
        input.addEventListener('blur', function(e) {
            if (e.target.value && !e.target.value.includes(',')) {
                let value = e.target.value.replace(/[^\d]/g, '');
                if (value) {
                    e.target.value = parseInt(value).toLocaleString('vi-VN');
                }
            }
        });
    });
    
    // Format currency input
    function formatCurrency(input) {
        let value = input.value.replace(/,/g, '');
        if (!isNaN(value) && value !== '') {
            input.value = parseInt(value).toLocaleString('vi-VN');
        }
    }
    
    // Update profile card dynamically
    function updateProfileCard() {
        const height = heightInput ? heightInput.value : '';
        const weight = weightInput ? weightInput.value : '';
        
        // Update height/weight tags
        const profileTagsDisplay = document.getElementById('profile-tags-display');
        if (profileTagsDisplay) {
            const selectedStyles = Array.from(document.querySelectorAll('.tag-checkbox.checked'))
                .map(tag => {
                    const text = tag.querySelector('span').textContent;
                    return text.replace('✓ ', '').trim();
                });
            
            let tagsHTML = '';
            
            // Add height/weight tags if filled
            if (height) {
                tagsHTML += `<span class="tag">${height}cm</span>`;
            }
            if (weight) {
                tagsHTML += `<span class="tag">${weight}kg</span>`;
            }
            
            // Add selected styles
            selectedStyles.forEach(style => {
                tagsHTML += `<span class="tag highlight">${style}</span>`;
            });
            
            // Show placeholder if nothing selected
            if (!tagsHTML) {
                tagsHTML = '<span class="tag-placeholder">Chưa có thông tin</span>';
            }
            
            profileTagsDisplay.innerHTML = tagsHTML;
        }
        
        // Update occasions and budget
        const selectedOccasions = Array.from(document.querySelectorAll('.checkbox-item.checked'))
            .map(item => {
                const text = item.querySelector('span').textContent;
                return text.replace('☑ ', '').replace('☐ ', '').trim();
            });
        
        const profileStatsDisplay = document.getElementById('profile-stats-display');
        if (profileStatsDisplay) {
            let statsHTML = '';
            
            // Occasions
            if (selectedOccasions.length > 0) {
                statsHTML += `<span class="stat-item">☑ ${selectedOccasions.join(', ')}</span>`;
            } else {
                statsHTML += '<span class="stat-item">Chưa chọn địa điểm</span>';
            }
            
            // Budget range
            const budgetFrom = document.getElementById('budget-from');
            const budgetTo = document.getElementById('budget-to');
            
            if (budgetFrom && budgetTo && budgetFrom.value && budgetTo.value) {
                const fromValue = budgetFrom.value.replace(/,/g, '');
                const toValue = budgetTo.value.replace(/,/g, '');
                
                const from = parseInt(fromValue);
                const to = parseInt(toValue);
                
                const fromFormatted = from >= 1000000 ? (from/1000000).toFixed(1).replace('.0', '') + ' triệu' : (from/1000) + 'k';
                const toFormatted = to >= 1000000 ? (to/1000000).toFixed(1).replace('.0', '') + ' triệu' : (to/1000) + 'k';
                
                statsHTML += `<span class="stat-range">${fromFormatted} – ${toFormatted} đ</span>`;
            } else {
                statsHTML += '<span class="stat-range">--</span>';
            }
            
            profileStatsDisplay.innerHTML = statsHTML;
        }
    }
    
    // Save profile button
    const saveButtons = document.querySelectorAll('.btn-primary');
    saveButtons.forEach(btn => {
        btn.addEventListener('click', function(e) {
            e.preventDefault();
            
            // Validate form
            const height = heightInput ? heightInput.value : '';
            const weight = weightInput ? weightInput.value : '';
            const selectedStyles = document.querySelectorAll('.tag-checkbox.checked').length;
            const budgetFrom = document.getElementById('budget-from')?.value || '';
            const budgetTo = document.getElementById('budget-to')?.value || '';
            const selectedOccasions = document.querySelectorAll('.checkbox-item.checked').length;
            
            // Check if at least some fields are filled
            if (!height && !weight && selectedStyles === 0 && !budgetFrom && !budgetTo && selectedOccasions === 0) {
                window.showNotification('Vui lòng điền ít nhất một thông tin trước khi lưu!', 'error');
                return;
            }
            
            // Collect form data
            const profileData = {
                height: height || 'Chưa nhập',
                weight: weight || 'Chưa nhập',
                styles: Array.from(document.querySelectorAll('.tag-checkbox.checked'))
                    .map(tag => tag.querySelector('span').textContent.replace('✓ ', '').trim()),
                budgetFrom: budgetFrom || 'Chưa nhập',
                budgetTo: budgetTo || 'Chưa nhập',
                occasions: Array.from(document.querySelectorAll('.checkbox-item.checked'))
                    .map(item => {
                        const text = item.querySelector('span').textContent;
                        return text.replace('☑ ', '').replace('☐ ', '').trim();
                    })
            };
            
            console.log('Đã lưu hồ sơ:', profileData);
            
            // Update last update date
            const lastUpdateEl = document.getElementById('last-update');
            if (lastUpdateEl) {
                lastUpdateEl.textContent = `Cập nhật gần nhất: ${window.getCurrentDate()}`;
            }
            
            // Show success message
            window.showNotification('Hồ sơ thời trang đã được lưu thành công!');
        });
    });
    
    // Show notification
    function showNotification(message) {
        const notification = document.createElement('div');
        notification.style.cssText = `
            position: fixed;
            top: 80px;
            right: 24px;
            background: #10b981;
            color: white;
            padding: 16px 24px;
            border-radius: 8px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.15);
            z-index: 1000;
            animation: slideIn 0.3s ease-out;
        `;
        notification.textContent = message;
        
        // Add animation
        const style = document.createElement('style');
        style.textContent = `
            @keyframes slideIn {
                from {
                    transform: translateX(400px);
                    opacity: 0;
                }
                to {
                    transform: translateX(0);
                    opacity: 1;
                }
            }
        `;
        document.head.appendChild(style);
        
        document.body.appendChild(notification);
        
        setTimeout(() => {
            notification.style.animation = 'slideIn 0.3s ease-out reverse';
            setTimeout(() => notification.remove(), 300);
        }, 3000);
    }
    
    // Tab navigation
    const tabButtons = document.querySelectorAll('.tab-btn');
    tabButtons.forEach(btn => {
        btn.addEventListener('click', function() {
            // Remove active from all
            tabButtons.forEach(b => b.classList.remove('active'));
            // Add active to clicked
            this.classList.add('active');
            
            const tabName = this.textContent.trim();
            window.showNotification(`Chuyển đến tab: ${tabName}`);
        });
    });
    
    // Initialize - no pre-filled data
    updateProfileCard();
    
    console.log('Profile form initialized - empty state');
});
