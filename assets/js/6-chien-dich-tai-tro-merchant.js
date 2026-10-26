// Campaign Management

document.addEventListener('DOMContentLoaded', function() {
    
    // Sample campaign data
    let campaigns = [
        {
            id: 1,
            name: 'Linen đì làm - 01-28/10/2026',
            type: 'Trợph learn',
            position: 'Trending',
            budget: 3200000,
            impressions: 28800,
            clicks: 1008,
            ctr: 3.5,
            status: 'running'
        },
        {
            id: 2,
            name: 'Suncơne Falling 01 - 01-28/10/2026',
            type: 'Trợph learn',
            budget: 2400000,
            impressions: 0,
            clicks: 0,
            ctr: 0,
            status: 'paused'
        },
        {
            id: 3,
            name: 'Soft tailoring - 30/10/2026',
            type: 'Trợph learn',
            budget: 1500000,
            impressions: 0,
            clicks: 0,
            ctr: 0,
            status: 'pending'
        }
    ];
    
    let isEditMode = false;
    let currentEditId = null;
    
    // Initialize
    renderCampaigns();
    setupEventListeners();
    
    // Render campaigns table
    function renderCampaigns() {
        const tbody = document.getElementById('campaign-tbody');
        if (!tbody) return;
        
        tbody.innerHTML = '';
        
        if (campaigns.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" style="text-align: center; padding: 40px; color: #999;">
                        Chưa có chiến dịch nào. Click "Tạo chiến dịch" để bắt đầu.
                    </td>
                </tr>
            `;
            return;
        }
        
        campaigns.forEach(campaign => {
            const row = document.createElement('tr');
            row.dataset.id = campaign.id;
            row.innerHTML = `
                <td>
                    <div class="campaign-name-cell">${campaign.name}</div>
                    <div class="campaign-type-cell">${campaign.type}</div>
                </td>
                <td>${campaign.position || '--'}</td>
                <td>${formatPrice(campaign.budget)}</td>
                <td>${campaign.impressions.toLocaleString('vi-VN')} / ${campaign.clicks.toLocaleString('vi-VN')}</td>
                <td>${campaign.ctr.toFixed(2)}%</td>
                <td>
                    <span class="status-badge-campaign ${campaign.status}">
                        ${getStatusText(campaign.status)}
                    </span>
                </td>
            `;
            
            // Click to edit
            row.addEventListener('click', function() {
                openEditCampaign(campaign.id);
            });
            
            tbody.appendChild(row);
        });
    }
    
    function formatPrice(price) {
        return price.toLocaleString('vi-VN') + ' đ';
    }
    
    function getStatusText(status) {
        const statusMap = {
            'running': 'Đang chạy',
            'paused': 'Đần nhập',
            'pending': 'Chờ duyệt',
            'draft': 'Bản nháp'
        };
        return statusMap[status] || status;
    }
    
    // Setup event listeners
    function setupEventListeners() {
        // Create campaign button
        const btnCreate = document.getElementById('btn-create-campaign');
        if (btnCreate) {
            btnCreate.addEventListener('click', openCreateCampaign);
        }
        
        // Back button
        const btnBack = document.getElementById('btn-back');
        if (btnBack) {
            btnBack.addEventListener('click', closeCampaignDetail);
        }
        
        // Save draft button
        const btnSaveDraft = document.getElementById('btn-save-draft');
        if (btnSaveDraft) {
            btnSaveDraft.addEventListener('click', saveDraft);
        }
        
        // Approve button
        const btnApprove = document.getElementById('btn-approve');
        if (btnApprove) {
            btnApprove.addEventListener('click', submitForApproval);
        }
        
        // Style tags
        const styleTags = document.querySelectorAll('.style-tag-campaign');
        styleTags.forEach(tag => {
            tag.addEventListener('click', function() {
                this.classList.toggle('selected');
                updatePreview();
            });
        });
        
        // Form inputs - update preview on change
        const campaignName = document.getElementById('campaign-name');
        const campaignBrief = document.getElementById('campaign-brief');
        
        if (campaignName) {
            campaignName.addEventListener('input', updatePreview);
        }
        
        if (campaignBrief) {
            campaignBrief.addEventListener('input', updatePreview);
        }
        
        // Budget input - format currency
        const budgetInput = document.getElementById('campaign-budget');
        if (budgetInput) {
            budgetInput.addEventListener('input', function(e) {
                let value = e.target.value.replace(/[^\d]/g, '');
                if (value) {
                    e.target.value = parseInt(value).toLocaleString('vi-VN');
                }
            });
        }
    }
    
    // Open create campaign
    function openCreateCampaign() {
        isEditMode = false;
        currentEditId = null;
        
        // Hide campaign list
        const campaignSection = document.querySelector('.campaign-section');
        if (campaignSection) {
            campaignSection.style.display = 'none';
        }
        
        // Show campaign detail
        const campaignDetail = document.getElementById('campaign-detail');
        if (campaignDetail) {
            campaignDetail.style.display = 'block';
        }
        
        // Clear form
        clearForm();
        
        // Update title
        const detailTitle = document.getElementById('campaign-detail-title');
        if (detailTitle) {
            detailTitle.textContent = 'Tạo chiến dịch mới';
        }
    }
    
    // Open edit campaign
    function openEditCampaign(campaignId) {
        isEditMode = true;
        currentEditId = campaignId;
        
        const campaign = campaigns.find(c => c.id === campaignId);
        if (!campaign) return;
        
        // Hide campaign list
        const campaignSection = document.querySelector('.campaign-section');
        if (campaignSection) {
            campaignSection.style.display = 'none';
        }
        
        // Show campaign detail
        const campaignDetail = document.getElementById('campaign-detail');
        if (campaignDetail) {
            campaignDetail.style.display = 'block';
        }
        
        // Fill form with campaign data
        document.getElementById('campaign-name').value = campaign.name || '';
        document.getElementById('campaign-brief').value = campaign.brief || '';
        document.getElementById('campaign-budget').value = campaign.budget ? campaign.budget.toLocaleString('vi-VN') : '';
        document.getElementById('bid-strategy').value = campaign.position || '';
        
        // Update title
        const detailTitle = document.getElementById('campaign-detail-title');
        if (detailTitle) {
            detailTitle.textContent = `Chỉnh sửa - ${campaign.name}`;
        }
        
        updatePreview();
    }
    
    // Close campaign detail
    function closeCampaignDetail() {
        // Show campaign list
        const campaignSection = document.querySelector('.campaign-section');
        if (campaignSection) {
            campaignSection.style.display = 'block';
        }
        
        // Hide campaign detail
        const campaignDetail = document.getElementById('campaign-detail');
        if (campaignDetail) {
            campaignDetail.style.display = 'none';
        }
        
        isEditMode = false;
        currentEditId = null;
    }
    
    // Clear form
    function clearForm() {
        document.getElementById('campaign-name').value = '';
        document.getElementById('campaign-brief').value = '';
        document.getElementById('campaign-budget').value = '';
        document.getElementById('start-date').value = '';
        document.getElementById('end-date').value = '';
        document.getElementById('bid-strategy').value = '';
        document.getElementById('auto-approve').checked = false;
        
        // Clear style tags
        document.querySelectorAll('.style-tag-campaign').forEach(tag => {
            tag.classList.remove('selected');
        });
        
        updatePreview();
    }
    
    // Update preview
    function updatePreview() {
        const name = document.getElementById('campaign-name').value || 'Tên chiến dịch';
        const brief = document.getElementById('campaign-brief').value || 'Mô tả chiến dịch của bạn...';
        
        // Get selected styles
        const selectedStyles = Array.from(document.querySelectorAll('.style-tag-campaign.selected'))
            .map(tag => tag.textContent.trim());
        
        // Update preview
        const previewName = document.getElementById('preview-campaign-name');
        const previewDesc = document.getElementById('preview-description');
        const previewTagsContainer = document.querySelector('.preview-tags');
        
        if (previewName) {
            previewName.textContent = name;
        }
        
        if (previewDesc) {
            previewDesc.textContent = brief;
        }
        
        if (previewTagsContainer) {
            if (selectedStyles.length > 0) {
                previewTagsContainer.innerHTML = selectedStyles
                    .map(style => `<span class="preview-tag">#${style}</span>`)
                    .join('');
            } else {
                previewTagsContainer.innerHTML = '<span class="preview-tag">#YourStyle</span>';
            }
        }
    }
    
    // Save draft
    function saveDraft() {
        const name = document.getElementById('campaign-name').value.trim();
        const brief = document.getElementById('campaign-brief').value.trim();
        const budgetStr = document.getElementById('campaign-budget').value.replace(/[^\d]/g, '');
        const budget = parseInt(budgetStr) || 0;
        const position = document.getElementById('bid-strategy').value.trim();
        const startDate = document.getElementById('start-date').value;
        const endDate = document.getElementById('end-date').value;
        
        // Validation
        if (!name) {
            window.showNotification('Vui lòng nhập tên chiến dịch!', 'error');
            return;
        }
        
        // Get selected styles
        const selectedStyles = Array.from(document.querySelectorAll('.style-tag-campaign.selected'))
            .map(tag => tag.dataset.style);
        
        const campaignData = {
            name,
            brief,
            type: 'Trợph learn',
            budget,
            position: position || 'Trending',
            impressions: 0,
            clicks: 0,
            ctr: 0,
            status: 'draft',
            styles: selectedStyles,
            startDate,
            endDate
        };
        
        if (isEditMode && currentEditId) {
            // Update existing campaign
            const campaign = campaigns.find(c => c.id === currentEditId);
            if (campaign) {
                Object.assign(campaign, campaignData);
                window.showNotification('Đã lưu bản nháp thành công!');
            }
        } else {
            // Create new campaign
            campaignData.id = Math.max(...campaigns.map(c => c.id), 0) + 1;
            campaigns.push(campaignData);
            window.showNotification('Đã lưu bản nháp thành công!');
        }
        
        renderCampaigns();
        closeCampaignDetail();
    }
    
    // Submit for approval
    function submitForApproval() {
        const name = document.getElementById('campaign-name').value.trim();
        const brief = document.getElementById('campaign-brief').value.trim();
        const budgetStr = document.getElementById('campaign-budget').value.replace(/[^\d]/g, '');
        const budget = parseInt(budgetStr) || 0;
        const position = document.getElementById('bid-strategy').value.trim();
        const startDate = document.getElementById('start-date').value;
        const endDate = document.getElementById('end-date').value;
        
        // Full validation
        if (!name) {
            window.showNotification('Vui lòng nhập tên chiến dịch!', 'error');
            return;
        }
        
        if (!brief) {
            window.showNotification('Vui lòng nhập mô tả chiến dịch!', 'error');
            return;
        }
        
        if (!budget || budget === 0) {
            window.showNotification('Vui lòng nhập ngân sách!', 'error');
            return;
        }
        
        if (!startDate || !endDate) {
            window.showNotification('Vui lòng chọn ngày bắt đầu và kết thúc!', 'error');
            return;
        }
        
        // Get selected styles
        const selectedStyles = Array.from(document.querySelectorAll('.style-tag-campaign.selected'))
            .map(tag => tag.dataset.style);
        
        if (selectedStyles.length === 0) {
            window.showNotification('Vui lòng chọn ít nhất 1 phong cách!', 'error');
            return;
        }
        
        const campaignData = {
            name,
            brief,
            type: 'Trợph learn',
            budget,
            position: position || 'Trending',
            impressions: 0,
            clicks: 0,
            ctr: 0,
            status: 'pending',
            styles: selectedStyles,
            startDate,
            endDate
        };
        
        if (isEditMode && currentEditId) {
            // Update existing campaign
            const campaign = campaigns.find(c => c.id === currentEditId);
            if (campaign) {
                Object.assign(campaign, campaignData);
                window.showNotification('Đã gửi chiến dịch để xét duyệt!');
            }
        } else {
            // Create new campaign
            campaignData.id = Math.max(...campaigns.map(c => c.id), 0) + 1;
            campaigns.push(campaignData);
            window.showNotification('Đã gửi chiến dịch để xét duyệt!');
        }
        
        renderCampaigns();
        closeCampaignDetail();
    }
    
    // Export for debugging
    window.getCampaigns = () => campaigns;
    
    console.log('Campaign management initialized with', campaigns.length, 'campaigns');
});
