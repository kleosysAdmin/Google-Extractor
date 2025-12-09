document.addEventListener('DOMContentLoaded', function () {
    const container = document.getElementById('gmb-detail-container');
    if (!container) return;

    const searchId = container.getAttribute('data-search-id');

    // DOM
    const queryPlaceholder = document.getElementById('query-placeholder');
    const resultsCountSpan = document.getElementById('results-count');
    const tableBody = document.getElementById('results-tbody');
    const bulkExtractBtn = document.getElementById('bulk-extract-all-btn');
    const actionToastEl = document.getElementById('action-toast');
    const actionToast = new bootstrap.Toast(actionToastEl);
    const toastTitle = document.getElementById('toast-title');
    const toastBody = document.getElementById('toast-body-content');
    const liveIndicator = document.getElementById('live-indicator');
    const exportCsvLink = document.getElementById('export-csv-link');
    const paginationControls = document.getElementById('pagination-controls');
    const paginationSummary = document.getElementById('pagination-summary');

    const companySingleSearchApiUrl = '/api/company-extractor/start/';
    const companyBulkSearchApiUrl = '/api/company-extractor/bulk-start/';

    // Function to extract domain from URL
    function extractDomainFromUrl(url) {
        if (!url || url === 'N/A') return null;

        try {
            // Remove protocol and www
            let domain = url.replace(/^(https?:\/\/)?(www\.)?/, '');
            // Remove path and query parameters
            domain = domain.split('/')[0];
            // Remove port number if present
            domain = domain.split(':')[0];

            // More comprehensive TLD removal
            const tldPatterns = [
                /\.com$/, /\.org$/, /\.net$/, /\.co\.in$/, /\.co\.uk$/, /\.in$/,
                /\.us$/, /\.ca$/, /\.au$/, /\.info$/, /\.biz$/, /\.io$/,
                /\.co$/, /\.me$/, /\.tv$/, /\.app$/, /\.dev$/
            ];

            // Remove common TLD patterns
            for (const pattern of tldPatterns) {
                domain = domain.replace(pattern, '');
            }

            // If there are still dots, take only the first part
            if (domain.includes('.')) {
                domain = domain.split('.')[0];
            }

            return domain || null;
        } catch (error) {
            console.error('Error extracting domain from URL:', url, error);
            return null;
        }
    }

    // Ensure URL has protocol so anchor doesn't become a relative path
    function normalizeUrl(url) {
        if (!url || url === 'N/A') return '';
        return /^https?:\/\//i.test(url) ? url : `https://${url}`;
    }


    let currentLeads = [];
    let currentPage = 1;
    const LEADS_PER_PAGE = 10;
    let isPolling = true;
    let isJobCompleted = false;

    // Function to check job status
    async function checkJobStatus() {
        try {
            const response = await fetch('/gmb/api/search-history/');
            if (!response.ok) return null;
            
            const data = await response.json();
            const currentJob = data.find(item => item.id == searchId);
            
            if (currentJob) {
                console.log(`[DEBUG] Job status: ${currentJob.status}`);
                return currentJob.status;
            }
            return null;
        } catch (error) {
            console.error('Error checking job status:', error);
            return null;
        }
    }

    // Function to update UI based on completion status
    function updateUIForCompletion() {
        if (isJobCompleted && liveIndicator) {
            // Remove live indicator
            liveIndicator.style.display = 'none';
            
            // Update the text to show completion
            const indicatorContainer = liveIndicator.parentElement;
            if (indicatorContainer) {
                indicatorContainer.innerHTML = `
                    <span class="badge bg-success me-2">
                        <i class="bi bi-check-circle"></i> Completed
                    </span>
                    <small class="text-muted">Final results loaded</small>
                `;
            }
        }
    }

    async function fetchAndDisplayLeads() {
        // Check job status first
        const jobStatus = await checkJobStatus();
        if (jobStatus === 'COMPLETED' && !isJobCompleted) {
            isJobCompleted = true;
            isPolling = false;
            updateUIForCompletion();
            console.log('[DEBUG] Job completed - stopping polling');
        }

        const leadsApiUrl = `/gmb/api/search-history/${searchId}/download/`;
        console.log(`[DEBUG] Fetching leads from: ${leadsApiUrl}`);
        try {
            const response = await fetch(leadsApiUrl);
            if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);

            const leads = await response.json();
            console.log(`[DEBUG] Received ${leads.length} leads`);

            if (leads.length > 0) {
                const query = leads[0].business_leads_keyword || 'Search Results';
                queryPlaceholder.textContent = query;

                if (leads.length !== currentLeads.length) {
                    currentLeads = leads;
                    resultsCountSpan.textContent = currentLeads.length;
                    
                    // Add animation for new entries
                    resultsCountSpan.style.transform = 'scale(1.1)';
                    setTimeout(() => {
                        resultsCountSpan.style.transform = 'scale(1)';
                    }, 200);
                    
                    // Pulse the live indicator when new data arrives
                    if (liveIndicator) {
                        liveIndicator.style.animation = 'pulse 0.5s ease-in-out';
                        setTimeout(() => {
                            liveIndicator.style.animation = '';
                        }, 500);
                    }
                    
                    renderPage(currentPage);
                }
                
                populateTable(leads);
                bulkExtractBtn.disabled = false;
                exportCsvLink.classList.remove('disabled');
                exportCsvLink.href = `/gmb/api/search-history/${searchId}/download/?format=csv`;
            } else {
                queryPlaceholder.textContent = 'Search Results';
                if (currentLeads.length === 0) {
                    tableBody.innerHTML = `<tr><td colspan="7" class="text-center p-5">No leads found for this search.</td></tr>`;
                }
            }
        } catch (error) {
            console.error('Error fetching leads:', error);
            if (currentLeads.length === 0) {
                tableBody.innerHTML = `<tr><td colspan="7" class="text-center p-5 text-danger">Failed to load leads.</td></tr>`;
            }
        }
    }

    function renderPage(page) {
        currentPage = page;
        const start = (page - 1) * LEADS_PER_PAGE;
        const end = start + LEADS_PER_PAGE;
        const paginatedLeads = currentLeads.slice(start, end);

        populateTable(paginatedLeads, start);
        renderPaginationControls();
    }

    function populateTable(leads, start) {
        let rowsHtml = '';
        leads.forEach((lead, index) => {
            const companyName = lead.business_leads_name || '';
            const websiteUrl = lead.business_leads_website || '';
            const websiteHref = normalizeUrl(websiteUrl);
            const domain = extractDomainFromUrl(websiteUrl);

            rowsHtml += `
                <tr>
                    <td>${companyName}</td>
                    <td>${lead.business_leads_address || 'N/A'}</td>
                    <td>${lead.business_leads_phone_number || 'N/A'}</td>
                    <td>${lead.business_leads_email || 'N/A'}</td>
                    <td>${websiteHref ? `<a href="${websiteHref}" target="_blank" rel="noopener noreferrer">${websiteUrl}</a>` : 'N/A'}</td>
                    <td>${lead.business_leads_rating || 'N/A'}</td>
                    <td>
                        <button class="btn btn-sm btn-outline-primary extract-btn"
                                data-company-name="${companyName.replace(/"/g, '&quot;')}"
                                data-website-url="${websiteUrl.replace(/"/g, '&quot;')}"
                                data-domain="${domain ? domain.replace(/"/g, '&quot;') : ''}">
                            <i class="bi bi-box-arrow-in-right"></i> Extract
                        </button>
                    </td>
                </tr>
            `;
        });
        tableBody.innerHTML = rowsHtml;
    }

    function renderPaginationControls() {
        const totalPages = Math.ceil(currentLeads.length / LEADS_PER_PAGE);
        paginationControls.innerHTML = '';

        if (totalPages <= 1) {
            paginationSummary.textContent = `Showing ${currentLeads.length} of ${currentLeads.length} results`;
            return;
        }

        const startResult = (currentPage - 1) * LEADS_PER_PAGE + 1;
        const endResult = Math.min(currentPage * LEADS_PER_PAGE, currentLeads.length);
        paginationSummary.textContent = `Showing ${startResult}-${endResult} of ${currentLeads.length} results`;

        let paginationHtml = '<ul class="pagination mb-0">';

        // Previous button
        paginationHtml += `
            <li class="page-item ${currentPage === 1 ? 'disabled' : ''}">
                <a class="page-link" href="#" data-page="${currentPage - 1}">Previous</a>
            </li>
        `;

        // Page numbers
        for (let i = 1; i <= totalPages; i++) {
            paginationHtml += `
                <li class="page-item ${currentPage === i ? 'active' : ''}">
                    <a class="page-link" href="#" data-page="${i}">${i}</a>
                </li>
            `;
        }

        // Next button
        paginationHtml += `
            <li class="page-item ${currentPage === totalPages ? 'disabled' : ''}">
                <a class="page-link" href="#" data-page="${currentPage + 1}">Next</a>
            </li>
        `;

        paginationHtml += '</ul>';
        paginationControls.innerHTML = paginationHtml;
    }

    async function startSingleCompanyExtraction(button) {
        const websiteUrl = button.getAttribute('data-website-url');
        const domain = button.getAttribute('data-domain');
        const companyName = button.getAttribute('data-company-name');

        // Use domain if available, otherwise fall back to company name
        const searchQuery = domain || companyName;

        if (!searchQuery) {
            showToast('Error', 'No domain or company name available for extraction.', 'danger');
            return;
        }

        button.disabled = true;
        button.innerHTML = `<span class="spinner-border spinner-border-sm"></span>`;

        try {
            const payload = {
                'company_name': searchQuery,
                'max_results': 50
            };

            const response = await fetch(companySingleSearchApiUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCookie('csrftoken')
                },
                body: JSON.stringify(payload)
            });

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.error || 'API request failed.');
            }

            const result = await response.json();
            showToast('Success', `Extraction started for "${searchQuery}".`, 'success');
            button.innerHTML = `<i class="bi bi-check-circle"></i> Started`;
            button.classList.replace('btn-outline-primary', 'btn-success');

            if (result.query_id) {
                const resultUrl = `/company/result/${result.query_id}/`;
                window.open(resultUrl, '_blank');
            }
        } catch (error) {
            console.error('Single extraction error:', error);
            showToast('Error', `Could not start extraction. ${error.message}`, 'danger');
            button.disabled = false;
            button.innerHTML = `<i class="bi bi-box-arrow-in-right"></i> Extract`;
        }
    }

    async function startBulkCompanyExtraction() {
        const buttons = Array.from(document.querySelectorAll('.extract-btn'));
        const domains = buttons.map(btn => {
            const domain = btn.getAttribute('data-domain');
            const companyName = btn.getAttribute('data-company-name');
            return domain || companyName;
        }).filter(query => query); // Remove null/empty values

        if (domains.length === 0) {
            showToast('Warning', 'No valid domains or company names found on this page to extract.', 'warning');
            return;
        }

        bulkExtractBtn.disabled = true;
        bulkExtractBtn.querySelector('span').classList.remove('d-none');

        try {
            const payload = {
                company_names: domains
            };

            const response = await fetch(companyBulkSearchApiUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCookie('csrftoken')
                },
                body: JSON.stringify(payload)
            });

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.error || 'Bulk API request failed.');
            }

            const result = await response.json();
            showToast('Success', `Bulk extraction started for ${domains.length} companies.`, 'success');
            bulkExtractBtn.innerHTML = `<i class="bi bi-check-circle-fill"></i> Jobs Started`;
            document.querySelectorAll('.extract-btn').forEach(btn => {
                btn.disabled = true;
                btn.innerHTML = `<i class="bi bi-clock-history"></i> Queued`;
            });

            if (result.job_id) {
                const bulkResultUrl = `/company/bulk/status/${result.job_id}/`;
                window.open(bulkResultUrl, '_blank');
            }
        } catch (error) {
            console.error('Bulk extraction error:', error);
            showToast('Error', `Could not start bulk extraction. ${error.message}`, 'danger');
            bulkExtractBtn.disabled = false;
            bulkExtractBtn.querySelector('span').classList.add('d-none');
        }
    }

    // Event Listeners
    tableBody.addEventListener('click', function (event) {
        const button = event.target.closest('.extract-btn');
        if (button) {
            startSingleCompanyExtraction(button);
        }
    });

    paginationControls.addEventListener('click', function(event) {
        event.preventDefault();
        const target = event.target;
        if (target.tagName === 'A' && target.hasAttribute('data-page')) {
            const page = parseInt(target.getAttribute('data-page'));
            if (!isNaN(page)) {
                renderPage(page);
            }
        }
    });

    bulkExtractBtn.addEventListener('click', startBulkCompanyExtraction);

    // Helper Functions
    function showToast(title, message, type = 'success') {
        toastTitle.textContent = title;
        toastBody.textContent = message;
        const header = actionToastEl.querySelector('.toast-header');
        header.className = 'toast-header text-white';
        header.classList.add(`bg-${type}`);
        actionToast.show();
    }

    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }

    // Initial load
    fetchAndDisplayLeads();
    
    // Real-time polling for live updates
    const pollInterval = setInterval(() => {
        if (isPolling && !isJobCompleted) {
            fetchAndDisplayLeads();
        } else if (isJobCompleted) {
            console.log('[DEBUG] Polling stopped - job completed');
            clearInterval(pollInterval);
        }
    }, 5000); // Poll every 5 seconds
    
    // Stop polling when page is hidden (optional optimization)
    document.addEventListener('visibilitychange', () => {
        if (!isJobCompleted) {
            isPolling = !document.hidden;
        }
    });
    
    // Clean up polling when page unloads
    window.addEventListener('beforeunload', () => {
        clearInterval(pollInterval);
    });
});