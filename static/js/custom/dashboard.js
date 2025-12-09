document.addEventListener('DOMContentLoaded', function () {
    const batchListTbody = document.getElementById('batch-list-tbody');
    const loadingSpinner = document.getElementById('loading-spinner');
    const batchListContainer = document.getElementById('batch-list-container');
    const noJobsMessage = document.getElementById('no-jobs-message');
    const autoRefreshToggle = document.getElementById('autoRefreshToggle');
    let refreshInterval;

    function getStatusBadge(status) {
        const statuses = {
            'running': '<span class="badge bg-primary">Running</span>',
            'done': '<span class="badge bg-success">Done</span>',
            'failed': '<span class="badge bg-danger">Failed</span>',
            'pending': '<span class="badge bg-warning text-dark">Pending</span>',
            'COMPLETED': '<span class="badge bg-success">Completed</span>',
            'RUNNING': '<span class="badge bg-primary">Running</span>',
            'FAILED': '<span class="badge bg-danger">Failed</span>'
        };
        return statuses[status] || `<span class="badge bg-secondary">${status}</span>`;
    }

    function getExtractorBadge(extractorType) {
        const badges = {
            'search': '<span class="badge bg-primary"><i class="bi bi-google me-1"></i>Search</span>',
            'gmb': '<span class="badge bg-info"><i class="bi bi-shop me-1"></i>GMB</span>',
            'company': '<span class="badge bg-warning text-dark"><i class="bi bi-buildings me-1"></i>Company</span>',
            'all': '<span class="badge bg-success"><i class="bi bi-collection me-1"></i>All</span>'
        };
        return badges[extractorType] || `<span class="badge bg-secondary">${extractorType}</span>`;
    }

    function calculateProgress(jobs) {
        const totalJobs = jobs.length;
        if (totalJobs === 0) return { percent: 0, text: '0/0' };
        const doneJobs = jobs.filter(job =>
            job.status === 'done' || job.status === 'failed' || job.status === 'COMPLETED' || job.status === 'FAILED'
        ).length;
        const percent = totalJobs > 0 ? Math.round((doneJobs / totalJobs) * 100) : 0;
        return { percent, text: `${doneJobs}/${totalJobs}` };
    }

    function createBatchRow(batch) {
        const keywords = batch.jobs ? batch.jobs.map(job => job.keyword || job.query_text) : [];
        let title = keywords.slice(0, 2).join(', ');
        if (keywords.length > 2) title += `... (+${keywords.length - 2} more)`;

        const progress = batch.jobs ? calculateProgress(batch.jobs) : { percent: 100, text: '1/1' };
        const createdAt = new Date(batch.created_at).toLocaleString();

        // Determine extractor type
        let extractorType = 'search'; // default
        if (batch.batch_id && batch.batch_id.includes('gmb')) extractorType = 'gmb';
        else if (batch.batch_id && batch.batch_id.includes('company')) extractorType = 'company';
        else if (batch.scrape_jobs_id) extractorType = 'gmb';
        else if (batch.queries) extractorType = 'company';

        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${getExtractorBadge(extractorType)}</td>
            <td>
                <div class="fw-bold">${title || batch.search_history_query || batch.scrape_jobs_query || 'Search'}</div>
                <div class="text-muted small">${batch.jobs ? batch.jobs.length + ' keyword(s)' : 'Single search'}</div>
            </td>
            <td>${createdAt}</td>
            <td>${getStatusBadge(batch.aggregate_status || batch.scrape_jobs_status || batch.status)}</td>
            <td>
                <div class="progress" style="height: 20px;">
                    <div class="progress-bar" role="progressbar" style="width: ${progress.percent}%;">
                        ${progress.text}
                    </div>
                </div>
            </td>
            <td>
                <button class="btn btn-sm btn-outline-primary view-details-btn" data-batch-id="${batch.batch_id || batch.scrape_jobs_id || batch.id}" data-extractor="${extractorType}">
                    <i class="bi bi-eye me-1"></i> View Details
                </button>
            </td>
        `;
        return row;
    }

    async function fetchAndRenderAllData() {
        try {
            // Fetch data from all three extractors
            const [searchData, gmbData, companyData] = await Promise.all([
                fetch('/search/api/dashboard/').then(r => r.ok ? r.json() : []),
                fetch('/gmb/api/search-history/').then(r => r.ok ? r.json() : []),
                fetch('/company/api/bulk/status/all/').then(r => r.ok ? r.json() : [])
            ]);

            // Transform data to common format
            const allBatches = [
                ...searchData.map(batch => ({ ...batch, type: 'search' })),
                ...gmbData.map(batch => ({
                    scrape_jobs_id: batch.search_history_id,
                    scrape_jobs_query: batch.search_history_query,
                    scrape_jobs_status: 'COMPLETED',
                    created_at: batch.search_history_created_at,
                    type: 'gmb'
                })),
                ...companyData.map(batch => ({ ...batch, type: 'company' }))
            ];

            // Sort by creation date (newest first)
            allBatches.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));

            if (loadingSpinner) loadingSpinner.style.display = 'none';

            if (allBatches.length === 0) {
                if (noJobsMessage) noJobsMessage.style.display = 'block';
                if (batchListContainer) batchListContainer.style.display = 'none';
                return;
            }

            if (noJobsMessage) noJobsMessage.style.display = 'none';
            if (batchListContainer) batchListContainer.style.display = 'block';

            if (batchListTbody) {
                batchListTbody.innerHTML = '';
                allBatches.forEach(batch => batchListTbody.appendChild(createBatchRow(batch)));
            }

            // Add event listeners for view details buttons
            document.querySelectorAll('.view-details-btn').forEach(btn => {
                btn.addEventListener('click', function () {
                    const batchId = this.dataset.batchId;
                    const extractor = this.dataset.extractor;
                    viewBatchDetails(batchId, extractor);
                });
            });

        } catch (error) {
            console.error("Failed to fetch dashboard data:", error);
            if (loadingSpinner) {
                loadingSpinner.innerHTML = '<div class="text-center p-5 text-danger">Could not load search history.</div>';
            }
        }
    }

    function viewBatchDetails(batchId, extractorType) {
        let url = '';
        switch (extractorType) {
            case 'gmb':
                url = `/gmb/?job_id=${batchId}`;
                break;
            case 'company':
                url = `/bulk/status/${batchId}/`;
                break;
            default:
                url = `/job/${batchId}/`;
        }
        window.location.href = url;
    }

    // Auto-refresh functionality
    function startAutoRefresh() {
        refreshInterval = setInterval(fetchAndRenderAllData, 10000);
    }

    function stopAutoRefresh() {
        if (refreshInterval) {
            clearInterval(refreshInterval);
        }
    }

    autoRefreshToggle.addEventListener('change', function () {
        if (this.checked) {
            startAutoRefresh();
        } else {
            stopAutoRefresh();
        }
    });

    // Initial load
    fetchAndRenderAllData();
    startAutoRefresh();
});