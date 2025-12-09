document.addEventListener('DOMContentLoaded', function () {
    // --- Element Selectors ---
    const batchId = document.getElementById('batch-id-display').textContent.replace('ID: ', '').trim();
    const loadingSpinner = document.getElementById('loading-spinner');
    const jobListContainer = document.getElementById('job-list-container');
    const jobListTbody = document.getElementById('job-list-tbody');

    // Summary Cards
    const batchStatusEl = document.getElementById('batch-aggregate-status');
    const totalUrlsEl = document.getElementById('batch-total-urls');
    const exportLink = document.getElementById('export-batch-csv-link');

    // Modal Elements
    const resultsModal = new bootstrap.Modal(document.getElementById('jobResultsModal'));
    const modalKeyword = document.getElementById('modal-keyword');
    const modalBody = document.getElementById('modal-body-content');

    // --- Helper Functions ---
    function getStatusBadge(status) {
        switch (status) {
            case 'running': return '<span class="badge bg-primary">Running</span>';
            case 'fetching_more': return '<span class="badge bg-info">Fetching More</span>';
            case 'done': return '<span class="badge bg-success">Done</span>';
            case 'failed': return '<span class="badge bg-danger">Failed</span>';
            case 'pending': return '<span class="badge bg-warning text-dark">Pending</span>';
            default: return `<span class="badge bg-secondary">${status}</span>`;
        }
    }

    function createJobRow(job) {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td class="fw-bold">${job.keyword}</td>
            <td>${getStatusBadge(job.status)}</td>
            <td>${job.url_count}</td>
            <td>
                <button class="btn btn-sm btn-outline-primary view-results-btn" data-job-id="${job.id}" data-keyword="${job.keyword}">
                    <i class="bi bi-card-list me-1"></i> View Results
                </button>
            </td>
        `;
        return row;
    }

    // --- Modal Logic ---
    async function showJobResults(jobId, keyword) {
        modalKeyword.textContent = keyword;
        modalBody.innerHTML = '<div class="text-center p-4"><div class="spinner-border"></div></div>'; // Loading state
        resultsModal.show();

        try {
            const response = await fetch(`/api/jobs/${jobId}/`);
            if (!response.ok) throw new Error('Failed to load job details.');
            const jobData = await response.json();

            if (!jobData.urls || jobData.urls.length === 0) {
                modalBody.innerHTML = '<p class="text-center text-muted">No URLs or contact information found for this job yet.</p>';
                return;
            }

            let resultsHtml = '<ul class="list-group">';
            jobData.urls.forEach(url => {
                resultsHtml += `
                    <li class="list-group-item">
                        <div class="d-flex w-100 justify-content-between">
                            <h6 class="mb-1"><a href="${url.resulturl_url}" target="_blank">${url.resulturl_title || 'No Title'}</a></h6>
                        </div>
                        <p class="mb-1 small text-muted">${url.resulturl_url}</p>
                        ${url.contacts.map(c => `<span class="badge bg-light text-dark me-1">${c.contactinfo_kind}: ${c.contactinfo_value}</span>`).join('') || '<small>No contacts found on this page.</small>'}
                    </li>
                `;
            });
            resultsHtml += '</ul>';
            modalBody.innerHTML = resultsHtml;

        } catch (error) {
            console.error(error);
            modalBody.innerHTML = `<p class="text-center text-danger">${error.message}</p>`;
        }
    }

    // Add event listener for modal buttons (using event delegation)
    jobListTbody.addEventListener('click', function (event) {
        const target = event.target.closest('.view-results-btn');
        if (target) {
            const jobId = target.dataset.jobId;
            const keyword = target.dataset.keyword;
            showJobResults(jobId, keyword);
        }
    });

    // --- Main Fetch Function ---
    async function fetchAndRenderBatchDetails() {
        try {
            const response = await fetch('/api/dashboard/');
            if (!response.ok) throw new Error('Failed to load data.');
            const allBatches = await response.json();

            const currentBatch = allBatches.find(b => b.batch_id === batchId);

            if (!currentBatch) {
                loadingSpinner.innerHTML = '<p class="text-danger">Batch not found.</p>';
                return;
            }

            loadingSpinner.style.display = 'none';
            jobListContainer.style.display = 'block';

            // Update summary cards
            batchStatusEl.innerHTML = getStatusBadge(currentBatch.aggregate_status);
            const totalUrls = currentBatch.jobs.reduce((sum, job) => sum + job.url_count, 0);
            totalUrlsEl.textContent = totalUrls;

            // Update export link
            if (currentBatch.aggregate_status === 'done') {
                exportLink.href = `/export/batch/${batchId}/`;
                exportLink.classList.remove('disabled');
            }

            // Render individual jobs
            jobListTbody.innerHTML = '';
            currentBatch.jobs.forEach(job => {
                jobListTbody.appendChild(createJobRow(job));
            });

        } catch (error) {
            console.error(error);
            loadingSpinner.innerHTML = `<p class="text-danger">${error.message}</p>`;
        }
    }

    // --- Initial Load and Polling ---
    fetchAndRenderBatchDetails();
    setInterval(fetchAndRenderBatchDetails, 7000); // Refresh every 7 seconds
});