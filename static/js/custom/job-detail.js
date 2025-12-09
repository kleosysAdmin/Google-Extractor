document.addEventListener('DOMContentLoaded', function () {
    const container = document.getElementById('job-detail-container');
    if (!container) {
        console.error("Critical Error: Job Detail container not found.");
        return;
    }
    const jobId = container.dataset.jobId;

    // --- DOM Elements ---
    const keywordTitle = document.getElementById('job-keyword-title');
    const statusBadge = document.getElementById('job-status-badge');
    const urlCount = document.getElementById('url-count');
    const exportLink = document.getElementById('export-job-csv-link');
    const fetchMoreBtn = document.getElementById('fetch-more-btn');
    const fetchStatusDiv = document.getElementById('fetch-status');
    const bulkExtractAllBtn = document.getElementById('bulk-extract-all-btn');
    const restartJobBtn = document.getElementById('restart-job-btn');
    const resultsTbody = document.getElementById('results-tbody');
    const resultsTable = $('#results-table');

    const actionToastEl = document.getElementById('action-toast');
    const toastTitle = document.getElementById('toast-title');
    const toastBody = document.getElementById('toast-body-content');
    const actionToast = new bootstrap.Toast(actionToastEl);

    let intervalId;
    let jobDataCache = [];

    // --- Initial Loader ---
    if (resultsTbody) {
        resultsTbody.innerHTML = '<tr><td colspan="12" class="text-center p-5"><div class="spinner-border"></div><p class="mt-2">Loading initial results...</p></td></tr>';
    }

    // --- Helper: Status Badge ---
    function getStatusBadge(status) {
        const statuses = {
            'running': '<span class="badge bg-primary fs-6">Running</span>',
            'fetching_more': '<span class="badge bg-info fs-6">Fetching More</span>',
            'done': '<span class="badge bg-success fs-6">Done</span>',
            'failed': '<span class="badge bg-danger fs-6">Failed</span>',
            'pending': '<span class="badge bg-warning text-dark fs-6">Pending</span>'
        };
        return statuses[status] || `<span class="badge bg-secondary fs-6">${status}</span>`;
    }

    // --- Helper: Clickable link formatting ---
    function createClickableLink(value, kind) {
        if (!value) return '<span class="text-muted small">N/A</span>';

        // Show only first part of long URLs
        const displayText = value.length > 30 ? value.substring(0, 25) + '...' : value;

        // For URL, LinkedIn, Facebook, Instagram, etc.
        if (
            kind === 'url' ||
            kind.startsWith('social:') ||
            kind.toLowerCase().includes('linkedin') ||
            kind.toLowerCase().includes('facebook') ||
            kind.toLowerCase().includes('instagram') ||
            kind.toLowerCase().includes('twitter')
        ) {
            return `<a href="${value}" target="_blank" rel="noopener noreferrer" title="${value}">${displayText}</a>`;
        }

        // For email
        if (kind === 'email') {
            return `<a href="mailto:${value}" title="${value}">${value}</a>`;
        }

        // For phone
        if (kind === 'phone') {
            return `<a href="tel:${value}" title="${value}">${value}</a>`;
        }

        return value;
    }


    // --- Helper: Render list cells ---
    function renderCellList(items, kind) {
        if (!items || items.length === 0) return '<span class="text-muted small">N/A</span>';
        const listItems = items.map(item => 
            `<div class="text-truncate" style="max-width: 200px;">${createClickableLink(item, kind)}</div>`
        ).join('');
        return `<div class="d-flex flex-column gap-1">${listItems}</div>`;
    }


    // --- Helper: Toast Message ---
    function showToast(title, message, type = 'success') {
        toastTitle.textContent = title;
        toastBody.textContent = message;
        const header = actionToastEl.querySelector('.toast-header');
        header.className = 'toast-header text-white';
        header.classList.add(`bg-${type}`);
        actionToast.show();
    }

    // --- CSRF ---
    function getCsrfToken() {
        const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]');
        return csrfToken ? csrfToken.value : getCookie('csrftoken');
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

    //  API CALLS
    // --- Start single company extractor ---
    async function startSingleCompanyExtraction(companyName, button) {
        if (!companyName || companyName === 'N/A') return alert('Invalid company name');

        button.disabled = true;
        button.innerHTML = `<span class="spinner-border spinner-border-sm"></span>`;
        try {
            const response = await fetch('/api/company-extractor/start/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCsrfToken()
                },
                body: JSON.stringify({ company_name: companyName })
            });
            const data = await response.json();
            if (data.success) {
                showToast('Company Extractor', data.message, 'success');
                button.innerHTML = `<i class="bi bi-check-circle"></i> Started`;
                button.classList.replace('btn-outline-primary', 'btn-success');
                window.open(data.redirect_url, '_blank');
            } else {
                throw new Error(data.error || 'Failed to start extractor');
            }
        } catch (err) {
            console.error(err);
            showToast('Error', err.message, 'danger');
            button.disabled = false;
            button.innerHTML = `<i class="bi bi-box-arrow-in-right"></i> Extract`;
        }
    }

    // --- Bulk extraction ---
    async function startBulkCompanyExtraction() {
        const companyNames = jobDataCache
            .map(url => url.resulturl_company_name)
            .filter(name => name && name.trim() !== '' && name.trim() !== 'N/A');

        if (companyNames.length === 0) {
            showToast('Warning', 'No company names found to extract.', 'warning');
            return;
        }

        bulkExtractAllBtn.disabled = true;
        const spinner = bulkExtractAllBtn.querySelector('.spinner-border');
        if (spinner) spinner.classList.remove('d-none');

        try {
            const response = await fetch('/api/company-extractor/bulk-start/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCsrfToken()
                },
                // --- Changed 'companies' to 'company_names'
                body: JSON.stringify({ company_names: companyNames })
            });

            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Bulk extract failed');
            
            showToast('Bulk Extract Started', data.message, 'success');
            
            // --- Added redirection on success
            if (data.redirect_url) {
                window.open(data.redirect_url, '_blank');
            }

            bulkExtractAllBtn.innerHTML = `<i class="bi bi-check-circle-fill"></i> Jobs Started`;
            document.querySelectorAll('.btn-company-extractor').forEach(btn => {
                btn.disabled = true;
                btn.innerHTML = `<i class="bi bi-clock-history"></i> Queued`;
            });
        } catch (err) {
            console.error(err);
            showToast('Error', 'Could not start bulk extraction.', 'danger');
            bulkExtractAllBtn.disabled = false;
            if (spinner) spinner.classList.add('d-none');
        }
    }

    //  UI UPDATE
    function updateUIWithData(data) {
        jobDataCache = data.urls || [];
        if (keywordTitle) keywordTitle.textContent = `Keyword: "${data.searchjob_keyword}"`;
        if (statusBadge) statusBadge.innerHTML = getStatusBadge(data.searchjob_status);
        
        // Show/hide restart button based on status
        if (restartJobBtn) {
            if (data.searchjob_status === 'failed') {
                restartJobBtn.classList.remove('d-none');
            } else {
                restartJobBtn.classList.add('d-none');
            }
        }
        if (urlCount) urlCount.textContent = jobDataCache.length;

        renderTable(jobDataCache);

        const isFinished = ['done', 'failed'].includes(data.searchjob_status);
        if (isFinished) clearInterval(intervalId);

        if (exportLink) {
            exportLink.classList.toggle('disabled', !isFinished);
            if (isFinished) exportLink.href = `/export/job/${jobId}/`;
        }

        if (bulkExtractAllBtn) bulkExtractAllBtn.disabled = !(isFinished && jobDataCache.length > 0);
    }

    function renderTable(urls) {
        if ($.fn.DataTable.isDataTable(resultsTable)) resultsTable.DataTable().destroy();
        resultsTbody.innerHTML = '';

        if (!urls || urls.length === 0) {
            resultsTbody.innerHTML = '<tr><td colspan="12" class="text-center text-muted p-4">No pages found yet.</td></tr>';
            return;
        }

        const rows = urls.map(url => {
            const contacts = {
                email: [], phone: [],
                'social:linkedin': [], 'social:facebook': [],
                'social:instagram': [], 'social:twitter': [], 'social:whatsapp': []
            };
            if (url.contacts) {
                url.contacts.forEach(c => {
                    if (contacts[c.contactinfo_kind]) contacts[c.contactinfo_kind].push(c.contactinfo_value);
                });
            }

            const companyName = url.resulturl_company_name || 'N/A';
            const position = `Page ${url.resulturl_page_number || 'N/A'} - Rank ${url.resulturl_rank_on_page || 'N/A'}`;

            const actionBtn = companyName !== 'N/A'
                ? `<button class="btn btn-sm btn-outline-primary btn-company-extractor extract-btn" data-company-name="${companyName.replace(/"/g, '&quot;')}">
                        <i class="bi bi-box-arrow-in-right"></i> Extract
                   </button>`
                : '<span class="text-muted small">N/A</span>';

            return [
                position,
                `<div class="text-truncate" style="max-width: 250px;" title="${url.resulturl_url}">
                    <a href="${url.resulturl_url}" target="_blank" rel="noopener noreferrer">${url.resulturl_url}</a>
                </div>`,
                url.resulturl_header || '<span class="text-muted small">N/A</span>',
                companyName,
                renderCellList(contacts.email, 'email'),
                renderCellList(contacts.phone, 'phone'),
                renderCellList(contacts['social:linkedin'], 'social:linkedin'),
                renderCellList(contacts['social:facebook'], 'social:facebook'),
                renderCellList(contacts['social:instagram'], 'social:instagram'),
                renderCellList(contacts['social:twitter'], 'social:twitter'),
                renderCellList(contacts['social:whatsapp'], 'social:whatsapp'),
                `<div class="text-center">${actionBtn}</div>`
            ];
        });

        resultsTable.DataTable({ data: rows, order: [[0, 'asc']], scrollX: true });
    }

    // FETCH JOB POLLING

    function fetchJobData() {
        fetch(`/api/jobs/${jobId}/`)
            .then(res => res.json())
            .then(updateUIWithData)
            .catch(err => {
                console.error('Error fetching job data:', err);
                if (statusBadge) statusBadge.innerHTML = '<span class="badge bg-danger">Error</span>';
                clearInterval(intervalId);
            });
    }

    // RESTART JOB FUNCTIONALITY
    function restartJob() {
        if (restartJobBtn) {
            restartJobBtn.disabled = true;
            restartJobBtn.innerHTML = '<i class="bi bi-hourglass-split"></i> Restarting...';
        }

        fetch(`/search/api/jobs/${jobId}/restart/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.message) {
                showToast('success', 'Job Restarted', `Job restarted successfully! Status: ${data.status}`);
                // Refresh the data to show updated status
                fetchJobData();
            } else {
                throw new Error(data.error || 'Failed to restart job');
            }
        })
        .catch(error => {
            console.error('Error restarting job:', error);
            showToast('danger', 'Restart Failed', `Failed to restart job: ${error.message}`);
            // Reset button
            if (restartJobBtn) {
                restartJobBtn.disabled = false;
                restartJobBtn.innerHTML = '<i class="bi bi-arrow-clockwise"></i> Restart Job';
            }
        });
    }

    // Helper function to get CSRF token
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

    // EVENT HANDLERS

    if (bulkExtractAllBtn)
        bulkExtractAllBtn.addEventListener('click', startBulkCompanyExtraction);

    if (restartJobBtn)
        restartJobBtn.addEventListener('click', function() {
            if (confirm('Are you sure you want to restart this failed job? This will clear existing results and start fresh.')) {
                restartJob();
            }
        });

    if (resultsTbody)
        resultsTbody.addEventListener('click', function (event) {
            const button = event.target.closest('.extract-btn');
            if (button) startSingleCompanyExtraction(button.dataset.companyName, button);
        });

    const generateMoreBtn = document.getElementById('generate-more-btn');
    if (generateMoreBtn) {
        generateMoreBtn.addEventListener('click', async function () {
            const jobId = this.dataset.jobId;
            this.disabled = true;
            this.innerHTML = '<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> Generating...';

            try {
                const response = await fetch(`/search/api/jobs/${jobId}/fetch_more/`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': getCsrfToken()
                    }
                });

                const result = await response.json();

                if (!response.ok) {
                    throw new Error(result.error || `Server error: ${response.status}`);
                }

                showToast('Generate More', result.message, 'success');
                fetchJobData(); // Refresh data

            } catch (error) {
                console.error("Generate more failed:", error);
                showToast('Error', error.message, 'danger');
            } finally {
                this.disabled = false;
                this.innerHTML = '<i class="bi bi-plus-circle"></i> Generate More';
            }
        });
    }

    intervalId = setInterval(fetchJobData, 5000);
    fetchJobData();
});