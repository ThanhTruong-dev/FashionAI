// Product Catalog Management

document.addEventListener('DOMContentLoaded', function() {
    
    // Sample product data
    let products = [
        {
            id: 1,
            name: 'Sơ-mi Cotton Essential',
            price: 329000,
            image: 'https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=400&h=500&fit=crop',
            style: 'Minimalist',
            category: 'Áo sơ mi',
            url: 'shopee.vn/somicotton-essential-p.9',
            status: 'active'
        },
        {
            id: 2,
            name: 'Quần Tailored Straight',
            price: 449000,
            image: 'https://images.unsplash.com/photo-1473966968600-fa801b869a1a?w=400&h=500&fit=crop',
            style: 'Minimalist',
            category: 'Quần',
            url: 'lazada.vn/quan-tailored-straight-p.7',
            status: 'active'
        },
        {
            id: 3,
            name: 'Blazer Linen Sand',
            price: 499000,
            image: 'https://images.unsplash.com/photo-1507679799987-c73779587ccf?w=400&h=500&fit=crop',
            style: 'Smart casual',
            category: 'Áo khoác',
            url: 'shopee.vn/blazer-linen-sand-p.5',
            status: 'active'
        },
        {
            id: 4,
            name: 'Loafer Classic',
            price: 674000,
            image: 'https://images.unsplash.com/photo-1614252235316-8c857d38b5f4?w=400&h=500&fit=crop',
            style: 'Classic',
            category: 'Giày',
            url: 'shopee.vn/loafer-classic-p.11',
            status: 'active'
        },
        {
            id: 5,
            name: 'Áo Twill Blazer khóa',
            price: 799000,
            image: 'https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=400&h=500&fit=crop',
            style: 'Minimalist',
            category: 'Áo khoác',
            url: 'shopee.vn/twill-blazer-khoa-p.6',
            status: 'inactive'
        },
        {
            id: 6,
            name: 'Quần Linen Wide',
            price: 399000,
            image: 'https://images.unsplash.com/photo-1624378439575-d8705ad7ae80?w=400&h=500&fit=crop',
            style: 'Minimalist',
            category: 'Quần',
            url: 'lazada.vn/quan-linen-wide-p.3',
            status: 'inactive'
        }
    ];
    
    let currentEditId = null;
    let isAddMode = false;
    
    // Initialize
    renderProducts();
    setupEventListeners();
    
    // Render products table
    function renderProducts(filterText = '') {
        const tbody = document.getElementById('products-tbody');
        if (!tbody) return;
        
        // Filter products
        let filteredProducts = products;
        if (filterText) {
            filteredProducts = products.filter(p => 
                p.name.toLowerCase().includes(filterText.toLowerCase()) ||
                p.style.toLowerCase().includes(filterText.toLowerCase()) ||
                p.category.toLowerCase().includes(filterText.toLowerCase())
            );
        }
        
        tbody.innerHTML = '';
        
        filteredProducts.forEach(product => {
            const row = document.createElement('tr');
            row.innerHTML = `
                <td>
                    <input type="checkbox" class="product-checkbox" data-id="${product.id}">
                </td>
                <td>
                    <div class="product-image-cell">
                        <img src="${product.image}" alt="${product.name}">
                    </div>
                </td>
                <td class="product-name-cell">${product.name}</td>
                <td class="product-price-cell">${formatPrice(product.price)}</td>
                <td>${product.style}</td>
                <td class="product-url-cell">
                    <a href="https://${product.url}" target="_blank">${product.url}</a>
                </td>
                <td>
                    <span class="status-badge-product ${product.status}">
                        ${product.status === 'active' ? 'Đang hoạt động' : 'Ngừng hoạt động'}
                    </span>
                </td>
                <td>
                    <div class="action-buttons">
                        <button class="action-btn edit" data-id="${product.id}">Sửa</button>
                        <button class="action-btn delete" data-id="${product.id}">Xóa</button>
                    </div>
                </td>
            `;
            tbody.appendChild(row);
        });
        
        // Attach event listeners to action buttons
        attachActionListeners();
        
        // Update count
        updateProductCount(filteredProducts.length);
    }
    
    function formatPrice(price) {
        return price.toLocaleString('vi-VN') + ' đ';
    }
    
    function updateProductCount(count) {
        const tableInfo = document.querySelector('.table-info');
        if (tableInfo) {
            tableInfo.textContent = `Hiện 1-${count} từ ${count} sản phẩm`;
        }
        
        const pageDesc = document.querySelector('.page-description');
        if (pageDesc) {
            const activeCount = products.filter(p => p.status === 'active').length;
            pageDesc.textContent = `${count} sản phẩm • Giá của ${activeCount}/${count} • Nguồn: 2 giao diện và từ website của mình.`;
        }
    }
    
    // Setup event listeners
    function setupEventListeners() {
        // Add product button
        const btnAdd = document.getElementById('btn-add-product');
        if (btnAdd) {
            btnAdd.addEventListener('click', openAddModal);
        }
        
        // Modal close
        const modalClose = document.getElementById('modal-close');
        if (modalClose) {
            modalClose.addEventListener('click', closeModal);
        }
        
        // Cancel button
        const btnCancel = document.getElementById('btn-cancel');
        if (btnCancel) {
            btnCancel.addEventListener('click', closeModal);
        }
        
        // Save button
        const btnSave = document.getElementById('btn-save');
        if (btnSave) {
            btnSave.addEventListener('click', saveProduct);
        }
        
        // Close modal on outside click
        const modal = document.getElementById('edit-modal');
        if (modal) {
            modal.addEventListener('click', function(e) {
                if (e.target === modal) {
                    closeModal();
                }
            });
        }
        
        // Search input
        const searchInput = document.getElementById('search-input');
        if (searchInput) {
            searchInput.addEventListener('input', function(e) {
                renderProducts(e.target.value);
            });
        }
        
        // Select all checkbox
        const selectAll = document.getElementById('select-all');
        if (selectAll) {
            selectAll.addEventListener('change', function() {
                const checkboxes = document.querySelectorAll('.product-checkbox');
                checkboxes.forEach(cb => cb.checked = this.checked);
            });
        }
        
        // Style tags
        const styleTags = document.querySelectorAll('.style-tag');
        styleTags.forEach(tag => {
            tag.addEventListener('click', function() {
                this.classList.toggle('selected');
            });
        });
        
        // Image upload
        const uploadBtn = document.getElementById('upload-image-btn');
        const imageInput = document.getElementById('image-input');
        
        if (uploadBtn && imageInput) {
            uploadBtn.addEventListener('click', () => imageInput.click());
            
            imageInput.addEventListener('change', function(e) {
                const file = e.target.files[0];
                if (file) {
                    const reader = new FileReader();
                    reader.onload = function(event) {
                        const previewImg = document.getElementById('preview-img');
                        if (previewImg) {
                            previewImg.src = event.target.result;
                        }
                        window.showNotification('Đã tải ảnh lên thành công!');
                    };
                    reader.readAsDataURL(file);
                }
            });
        }
        
        // Filter tabs
        const filterTabs = document.querySelectorAll('.filter-tab');
        filterTabs.forEach(tab => {
            tab.addEventListener('click', function() {
                filterTabs.forEach(t => t.classList.remove('active'));
                this.classList.add('active');
                
                const tabText = this.textContent.trim();
                filterProductsByStatus(tabText);
            });
        });
    }
    
    function filterProductsByStatus(status) {
        const tbody = document.getElementById('products-tbody');
        if (!tbody) return;
        
        let filteredProducts = products;
        
        if (status === 'Đang hoạt động') {
            filteredProducts = products.filter(p => p.status === 'active');
        } else if (status === 'Ngừng hoạt động') {
            filteredProducts = products.filter(p => p.status === 'inactive');
        }
        
        tbody.innerHTML = '';
        
        filteredProducts.forEach(product => {
            const row = document.createElement('tr');
            row.innerHTML = `
                <td>
                    <input type="checkbox" class="product-checkbox" data-id="${product.id}">
                </td>
                <td>
                    <div class="product-image-cell">
                        <img src="${product.image}" alt="${product.name}">
                    </div>
                </td>
                <td class="product-name-cell">${product.name}</td>
                <td class="product-price-cell">${formatPrice(product.price)}</td>
                <td>${product.style}</td>
                <td class="product-url-cell">
                    <a href="https://${product.url}" target="_blank">${product.url}</a>
                </td>
                <td>
                    <span class="status-badge-product ${product.status}">
                        ${product.status === 'active' ? 'Đang hoạt động' : 'Ngừng hoạt động'}
                    </span>
                </td>
                <td>
                    <div class="action-buttons">
                        <button class="action-btn edit" data-id="${product.id}">Sửa</button>
                        <button class="action-btn delete" data-id="${product.id}">Xóa</button>
                    </div>
                </td>
            `;
            tbody.appendChild(row);
        });
        
        attachActionListeners();
        updateProductCount(filteredProducts.length);
    }
    
    // Attach action button listeners
    function attachActionListeners() {
        // Edit buttons
        const editButtons = document.querySelectorAll('.action-btn.edit');
        editButtons.forEach(btn => {
            btn.addEventListener('click', function() {
                const productId = parseInt(this.dataset.id);
                openEditModal(productId);
            });
        });
        
        // Delete buttons
        const deleteButtons = document.querySelectorAll('.action-btn.delete');
        deleteButtons.forEach(btn => {
            btn.addEventListener('click', function() {
                const productId = parseInt(this.dataset.id);
                deleteProduct(productId);
            });
        });
    }
    
    // Open add modal
    function openAddModal() {
        isAddMode = true;
        currentEditId = null;
        
        const modal = document.getElementById('edit-modal');
        const modalTitle = document.getElementById('modal-title');
        
        if (modalTitle) {
            modalTitle.textContent = 'Thêm sản phẩm mới';
        }
        
        // Clear form
        document.getElementById('product-name').value = '';
        document.getElementById('product-price').value = '';
        document.getElementById('product-url').value = '';
        document.getElementById('product-category').value = '';
        document.getElementById('product-active').checked = true;
        document.getElementById('preview-img').src = 'https://via.placeholder.com/400x500?text=Chọn+ảnh';
        document.getElementById('link-display').textContent = 'Chưa có link';
        
        // Clear style tags
        document.querySelectorAll('.style-tag').forEach(tag => {
            tag.classList.remove('selected');
        });
        
        if (modal) {
            modal.classList.add('active');
        }
    }
    
    // Open edit modal
    function openEditModal(productId) {
        isAddMode = false;
        currentEditId = productId;
        
        const product = products.find(p => p.id === productId);
        if (!product) return;
        
        const modal = document.getElementById('edit-modal');
        const modalTitle = document.getElementById('modal-title');
        
        if (modalTitle) {
            modalTitle.textContent = product.name;
        }
        
        // Fill form
        document.getElementById('product-name').value = product.name;
        document.getElementById('product-price').value = product.price.toLocaleString('vi-VN');
        document.getElementById('product-url').value = 'https://' + product.url;
        document.getElementById('product-active').checked = product.status === 'active';
        document.getElementById('preview-img').src = product.image;
        document.getElementById('link-display').textContent = 'https://' + product.url;
        
        // Set category
        const categoryOptions = document.getElementById('product-category').options;
        for (let i = 0; i < categoryOptions.length; i++) {
            if (categoryOptions[i].text === product.category) {
                categoryOptions[i].selected = true;
                break;
            }
        }
        
        // Select style tag
        document.querySelectorAll('.style-tag').forEach(tag => {
            if (tag.dataset.style.toLowerCase() === product.style.toLowerCase() ||
                tag.textContent.trim() === product.style) {
                tag.classList.add('selected');
            } else {
                tag.classList.remove('selected');
            }
        });
        
        if (modal) {
            modal.classList.add('active');
        }
    }
    
    // Close modal
    function closeModal() {
        const modal = document.getElementById('edit-modal');
        if (modal) {
            modal.classList.remove('active');
        }
        currentEditId = null;
        isAddMode = false;
    }
    
    // Save product
    function saveProduct() {
        const name = document.getElementById('product-name').value.trim();
        const priceStr = document.getElementById('product-price').value.replace(/[^\d]/g, '');
        const price = parseInt(priceStr);
        const url = document.getElementById('product-url').value.trim().replace('https://', '').replace('http://', '');
        const category = document.getElementById('product-category').selectedOptions[0]?.text || '';
        const isActive = document.getElementById('product-active').checked;
        const imageUrl = document.getElementById('preview-img').src;
        
        // Get selected style
        const selectedStyle = document.querySelector('.style-tag.selected');
        const style = selectedStyle ? selectedStyle.textContent.trim() : 'Minimalist';
        
        // Validation
        if (!name) {
            window.showNotification('Vui lòng nhập tên sản phẩm!', 'error');
            return;
        }
        
        if (!price || isNaN(price)) {
            window.showNotification('Vui lòng nhập giá hợp lệ!', 'error');
            return;
        }
        
        if (isAddMode) {
            // Add new product
            const newProduct = {
                id: Math.max(...products.map(p => p.id)) + 1,
                name,
                price,
                image: imageUrl,
                style,
                category: category || 'Chưa phân loại',
                url: url || 'shopee.vn/product',
                status: isActive ? 'active' : 'inactive'
            };
            
            products.push(newProduct);
            window.showNotification('Đã thêm sản phẩm mới thành công!');
        } else {
            // Update existing product
            const product = products.find(p => p.id === currentEditId);
            if (product) {
                product.name = name;
                product.price = price;
                product.image = imageUrl;
                product.style = style;
                product.category = category || product.category;
                product.url = url || product.url;
                product.status = isActive ? 'active' : 'inactive';
                
                window.showNotification('Đã cập nhật sản phẩm thành công!');
            }
        }
        
        renderProducts();
        closeModal();
    }
    
    // Delete product
    function deleteProduct(productId) {
        const product = products.find(p => p.id === productId);
        if (!product) return;
        
        if (confirm(`Bạn có chắc chắn muốn xóa sản phẩm "${product.name}"?`)) {
            products = products.filter(p => p.id !== productId);
            renderProducts();
            window.showNotification('Đã xóa sản phẩm thành công!');
        }
    }
    
    // Export function for debugging
    window.getProducts = () => products;
    
    console.log('Product catalog initialized with', products.length, 'products');
});
