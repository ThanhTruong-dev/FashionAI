// AI Stylist Page Functionality

document.addEventListener('DOMContentLoaded', function() {
    
    let uploadedImage = null;
    
    // Image upload handling
    const uploadArea = document.querySelector('.upload-area');
    const fileInput = document.createElement('input');
    fileInput.type = 'file';
    fileInput.accept = 'image/jpeg, image/png, image/jpg';
    fileInput.style.display = 'none';
    document.body.appendChild(fileInput);
    
    if (uploadArea) {
        uploadArea.addEventListener('click', function() {
            fileInput.click();
        });
        
        fileInput.addEventListener('change', function(e) {
            const file = e.target.files[0];
            if (file) {
                handleImageUpload(file);
            }
        });
        
        // Drag and drop
        uploadArea.addEventListener('dragover', function(e) {
            e.preventDefault();
            uploadArea.style.borderColor = '#8b5cf6';
            uploadArea.style.background = '#f9f5ff';
        });
        
        uploadArea.addEventListener('dragleave', function(e) {
            e.preventDefault();
            uploadArea.style.borderColor = '#e5e5e5';
            uploadArea.style.background = '#faf6f3';
        });
        
        uploadArea.addEventListener('drop', function(e) {
            e.preventDefault();
            uploadArea.style.borderColor = '#e5e5e5';
            uploadArea.style.background = '#faf6f3';
            
            const file = e.dataTransfer.files[0];
            if (file && file.type.startsWith('image/')) {
                handleImageUpload(file);
            }
        });
    }
    
    function handleImageUpload(file) {
        // Validate file size (max 10MB)
        const maxSize = 10 * 1024 * 1024; // 10MB
        if (file.size > maxSize) {
            window.showNotification('Ảnh quá lớn! Vui lòng chọn ảnh dưới 10MB.', 'error');
            return;
        }
        
        const reader = new FileReader();
        reader.onload = function(e) {
            const uploadText = uploadArea.querySelector('.upload-text');
            const uploadIcon = uploadArea.querySelector('.upload-icon');
            const uploadFormats = uploadArea.querySelector('.upload-formats');
            const uploadActionBtn = uploadArea.querySelector('.upload-action-btn');
            
            // Store uploaded image
            uploadedImage = {
                name: file.name,
                size: file.size,
                data: e.target.result
            };
            
            // Clear previous content
            const existingImg = uploadArea.querySelector('img');
            if (existingImg) {
                existingImg.remove();
            }
            
            // Show preview
            uploadIcon.style.display = 'none';
            uploadFormats.style.display = 'none';
            uploadActionBtn.style.display = 'none';
            uploadText.textContent = `✓ Đã tải lên: ${file.name}`;
            uploadText.style.color = '#10b981';
            uploadText.style.fontWeight = '600';
            
            // Create image preview
            const img = document.createElement('img');
            img.src = e.target.result;
            img.style.maxWidth = '200px';
            img.style.maxHeight = '200px';
            img.style.marginTop = '16px';
            img.style.borderRadius = '8px';
            img.style.objectFit = 'cover';
            img.style.boxShadow = '0 2px 8px rgba(0,0,0,0.1)';
            uploadArea.appendChild(img);
            
            // Add remove button
            const removeBtn = document.createElement('button');
            removeBtn.textContent = '✕ Xóa ảnh';
            removeBtn.style.cssText = `
                margin-top: 12px;
                padding: 6px 12px;
                background: white;
                border: 1px solid #e5e5e5;
                border-radius: 6px;
                cursor: pointer;
                font-size: 13px;
            `;
            removeBtn.addEventListener('click', function(e) {
                e.stopPropagation();
                resetUploadArea();
            });
            uploadArea.appendChild(removeBtn);
            
            // Update status
            const uploadStatus = document.getElementById('upload-status');
            if (uploadStatus) {
                uploadStatus.textContent = `✓ Đã tải lên 1 ảnh tham khảo`;
                uploadStatus.style.color = '#10b981';
            }
            
            window.showNotification('Ảnh đã được tải lên thành công!');
        };
        reader.readAsDataURL(file);
    }
    
    function resetUploadArea() {
        uploadedImage = null;
        
        const uploadText = uploadArea.querySelector('.upload-text');
        const uploadIcon = uploadArea.querySelector('.upload-icon');
        const uploadFormats = uploadArea.querySelector('.upload-formats');
        const uploadActionBtn = uploadArea.querySelector('.upload-action-btn');
        
        // Remove image and button
        const existingImg = uploadArea.querySelector('img');
        const removeBtn = uploadArea.querySelector('button');
        if (existingImg) existingImg.remove();
        if (removeBtn) removeBtn.remove();
        
        // Reset to original state
        uploadIcon.style.display = 'block';
        uploadFormats.style.display = 'block';
        uploadActionBtn.style.display = 'inline-block';
        uploadText.textContent = 'Kéo thả ảnh trang phục vào đây';
        uploadText.style.color = '';
        uploadText.style.fontWeight = '';
        
        const uploadStatus = document.getElementById('upload-status');
        if (uploadStatus) {
            uploadStatus.textContent = 'Chọn cơ ảnh mẫu tối đa, cho sẵn cấu trúc hay bắn giữ outfit mong muốn chọn từ đầu (ảnh công chúng hoặc ảnh nhân, gợi ý tốt hơn).';
            uploadStatus.style.color = '';
        }
        
        window.showNotification('Đã xóa ảnh tham khảo');
    }
    
    // Budget formatting
    const budgetInputs = document.querySelectorAll('.budget-input-ai');
    budgetInputs.forEach(input => {
        input.addEventListener('input', function(e) {
            // Remove all non-numeric characters
            let value = e.target.value.replace(/[^\d]/g, '');
            
            // Format with thousand separators
            if (value) {
                e.target.value = parseInt(value).toLocaleString('vi-VN');
            }
        });
        
        input.addEventListener('blur', function(e) {
            if (e.target.value && !e.target.value.includes(',')) {
                let value = e.target.value.replace(/[^\d]/g, '');
                if (value) {
                    e.target.value = parseInt(value).toLocaleString('vi-VN');
                }
            }
        });
    });
    
    // Outfit count selection
    const outfitInputs = document.querySelectorAll('input[name="outfit-count"]');
    outfitInputs.forEach(input => {
        input.addEventListener('change', function() {
            updateAICredits();
            updateOutfitCountDisplay();
        });
    });
    
    function updateAICredits() {
        const selectedOutfit = document.querySelector('input[name="outfit-count"]:checked');
        const creditsDisplay = document.getElementById('credits-needed');
        
        if (selectedOutfit && creditsDisplay) {
            const count = parseInt(selectedOutfit.value);
            // Calculate credits: 3 outfits = 1 credit, 5 outfits = 2 credits, 10 outfits = 3 credits
            let creditsNeeded = 0;
            if (count === 3) creditsNeeded = 1;
            else if (count === 5) creditsNeeded = 2;
            else if (count === 10) creditsNeeded = 3;
            
            creditsDisplay.textContent = `${creditsNeeded} lượt`;
        } else if (creditsDisplay) {
            creditsDisplay.textContent = '-- lượt';
        }
    }
    
    function updateOutfitCountDisplay() {
        const selectedOutfit = document.querySelector('input[name="outfit-count"]:checked');
        const display = document.getElementById('outfit-count-display');
        
        if (selectedOutfit && display) {
            display.textContent = `(${selectedOutfit.value} outfit đã chọn)`;
        } else if (display) {
            display.textContent = '(Chưa chọn)';
        }
    }
    
    // Generate button
    const generateBtn = document.querySelector('.generate-btn');
    if (generateBtn) {
        generateBtn.addEventListener('click', function(e) {
            e.preventDefault();
            
            // Validate form
            const validation = validateForm();
            if (!validation.valid) {
                window.showNotification(validation.message, 'error');
                return;
            }
            
            // Collect form data
            const formData = collectFormData();
            console.log('Form data:', formData);
            
            // Show loading state
            generateBtn.disabled = true;
            generateBtn.innerHTML = '<span>⏳</span> Đang tạo gợi ý...';
            
            // Simulate API call
            setTimeout(() => {
                generateBtn.disabled = false;
                generateBtn.innerHTML = '<span>✨</span> Tạo gợi ý';
                window.showNotification('Gợi ý trang phục đã được tạo thành công!');
                
                // Here you would typically redirect to results page
                // window.location.href = 'results.html';
            }, 2000);
        });
    }
    
    function validateForm() {
        // Check gender
        const gender = document.querySelector('input[name="gender"]:checked');
        if (!gender) {
            return { valid: false, message: 'Vui lòng chọn giới tính (Nam/Nữ)' };
        }
        
        // Check occasion
        const occasion = document.querySelector('input[name="occasion"]:checked');
        if (!occasion) {
            return { valid: false, message: 'Vui lòng chọn địa điểm dùng' };
        }
        
        // Check outfit count
        const outfitCount = document.querySelector('input[name="outfit-count"]:checked');
        if (!outfitCount) {
            return { valid: false, message: 'Vui lòng chọn số lượng outfit (3/5/10)' };
        }
        
        // Check if user has enough credits
        const creditsNeeded = parseInt(document.getElementById('credits-needed')?.textContent) || 0;
        const currentCredits = 12; // Get from header or API
        
        if (creditsNeeded > currentCredits) {
            return { valid: false, message: `Bạn cần ${creditsNeeded} lượt AI nhưng chỉ còn ${currentCredits} lượt` };
        }
        
        return { valid: true };
    }
    
    function collectFormData() {
        return {
            hasImage: uploadedImage !== null,
            imageName: uploadedImage?.name || null,
            gender: document.querySelector('input[name="gender"]:checked')?.value || 'Chưa chọn',
            occasion: document.querySelector('input[name="occasion"]:checked')?.value || 'Chưa chọn',
            style: document.getElementById('style-select')?.value || 'Chưa chọn',
            budgetFrom: document.getElementById('ai-budget-from')?.value || 'Chưa nhập',
            budgetTo: document.getElementById('ai-budget-to')?.value || 'Chưa nhập',
            outfitCount: document.querySelector('input[name="outfit-count"]:checked')?.value || 'Chưa chọn',
            creditsNeeded: document.getElementById('credits-needed')?.textContent || '-- lượt'
        };
    }
    
    // Style dropdown change
    const styleSelect = document.getElementById('style-select');
    if (styleSelect) {
        styleSelect.addEventListener('change', function() {
            if (this.value) {
                console.log('Selected style:', this.value);
            }
        });
    }
    
    // Gender selection change
    const genderInputs = document.querySelectorAll('input[name="gender"]');
    genderInputs.forEach(input => {
        input.addEventListener('change', function() {
            console.log('Selected gender:', this.value);
        });
    });
    
    // Occasion selection change
    const occasionInputs = document.querySelectorAll('input[name="occasion"]');
    occasionInputs.forEach(input => {
        input.addEventListener('change', function() {
            console.log('Selected occasion:', this.value);
        });
    });
    
    // Initialize - all empty
    updateAICredits();
    updateOutfitCountDisplay();
    
    console.log('AI Stylist form initialized - empty state');
});
