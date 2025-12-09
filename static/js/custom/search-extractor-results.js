document.addEventListener('DOMContentLoaded', function () {
    const accordionContainer = document.getElementById('results-accordion-container');
    const loadingIndicator = document.getElementById('loading-indicator');

    function getStatusBadge(status) {
        let badgeClass = 'bg-secondary';
        if (status === 'done') badgeClass = 'bg-success';
        else if (status === 'failed') badgeClass = 'bg-danger';
        else if (status === 'running' || status === 'fetching_more' || status === 'pending') badgeClass = 'bg-info text-dark';
        return `<span class="badge ${badgeClass} text-capitalize">${status.replace('_', ' ')}</span>`;
    }

    function formatBytes(kb) {
        if (!kb || kb === 0) return '0 KB';
        const k = 1024;
        const i = Math.floor(Math.log(kb) / Math.log(k));
        return `${parseFloat((kb / Math.pow(k, i)).toFixed(2))} ${['KB', 'MB', 'GB', 'TB'][i]}`;
    }

    /*
    Creates the complete HTML for a single accordion item, representing one batch.
     */
    function createBatchAccordionItem(batch) {
        const isSingleJob = batch.jobs.length === 1;
        const title = isSingleJob ? batch.jobs[0].keyword : `Bulk Search (${batch.jobs.length} keywords)`;
        const createdAt = new Date(batch.created_at).toLocaleString();
        const uniqueId = `collapse-${batch.batch_id.replace(/-/g, '')}`;

        const downloadButtonHtml = batch.aggregate_status === 'done' ?
            `<a href="/export/batch/${batch.batch_id}" class="btn btn-sm btn-outline-success" title="Download CSV for this Batch"><i class="bi bi-file-earmark-spreadsheet"></i> Export Batch</a>` : '';


        return `
            <div class="accordion-item" data-batch-id="${batch.batch_id}">
                <h2 class="accordion-header">
                    <button class="accordion-button collapsed" type="button" data-bs-toggle="collapse" data-bs-target="#${uniqueId}">
                        <div class="d-flex w-100 justify-content-between align-items-center pe-3">
                            <span class="fw-bold text-truncate" style="max-width: 40%;">${title}</span>
                            <div class="d-flex align-items-center">
                                <span class="d-none d-lg-block small text-muted me-3"><i class="bi bi-clock"></i> ${createdAt}</span>
                                <span class="me-3 batch-status">${getStatusBadge(batch.aggregate_status)}</span>
                                
                            </div>
                        </div>
                    </button>
                </h2>
                <div id="${uniqueId}" class="accordion-collapse collapse" data-bs-parent="#results-accordion-container">
                    <div class="accordion-body">
                        <div class="d-flex justify-content-end align-items-center p-2 bg-light rounded-top mb-2">
                            <span class="small text-muted me-3 batch-storage"><i class="bi bi-hdd"></i> Total Storage: ${formatBytes(batch.total_storage_kb)}</span>
                            <span class="batch-download-button">${downloadButtonHtml}</span>
                        </div>
                        <ul class="list-group list-group-flush">
                            ${batch.jobs.map(job => `
                                <li class="list-group-item d-flex justify-content-between align-items-center">
                                    <div>
                                        <strong>Keyword:</strong> ${job.keyword}
                                        <div class="small text-muted">
                                            <span>Results: ${job.url_count}</span> | <span>Storage: ${formatBytes(job.storage_kb)}</span>
                                        </div>
                                    </div>
                                    <div>
                                        ${getStatusBadge(job.status)}
                                        <a href="/job/${job.id}/" class="btn btn-sm btn-outline-primary ms-2">View Details</a>
                                        ${job.status === 'failed' ? `<button class="btn btn-sm btn-outline-warning ms-2 restart-job-btn" data-job-id="${job.id}">
                                            <i class="bi bi-arrow-clockwise"></i> Restart
                                        </button>` : ''}
                                    </div>
                                </li>`).join('')}
                        </ul>
                    </div>
                </div>
            </div>
        `;
    }

    /*
      Renders the accordion. Crucially, it updates existing items in place
      to avoid closing them when polling for live data.
     */
    function renderResults(batches) {
        if (loadingIndicator) loadingIndicator.style.display = 'none';

        if (batches.length === 0) {
            accordionContainer.innerHTML = `<div class="text-center p-5"><p class="text-muted">No search jobs found.</p></div>`;
            return;
        }

        const seenBatchIds = new Set();
        batches.forEach(batch => {
            seenBatchIds.add(batch.batch_id);
            let element = document.querySelector(`[data-batch-id="${batch.batch_id}"]`);

            if (element) {
                // If the batch item already exists, just update its status and storage.
                // This prevents the accordion from collapsing on every refresh.
                const statusEl = element.querySelector('.batch-status');
                const storageEl = element.querySelector('.batch-storage');
                const downloadEl = element.querySelector('.batch-download-button');

                if (statusEl) statusEl.innerHTML = getStatusBadge(batch.aggregate_status);
                if (storageEl) storageEl.innerHTML = `<i class="bi bi-hdd"></i> Total Storage: ${formatBytes(batch.total_storage_kb)}`;
                if (downloadEl) {
                    const hasButton = downloadEl.querySelector('a');
                    const shouldHaveButton = batch.aggregate_status === 'done';
                    if (shouldHaveButton && !hasButton) {
                        downloadEl.innerHTML = `<a href="/export/batch/${batch.batch_id}" class="btn btn-sm btn-outline-success" title="Download CSV"><i class="bi bi-file-earmark-spreadsheet"></i> Export Batch</a>`;
                    } else if (!shouldHaveButton && hasButton) {
                        downloadEl.innerHTML = '';
                    }
                }

            } else {
                // If it's a new batch, create the full HTML and add it to the top.
                accordionContainer.insertAdjacentHTML('beforeend', createBatchAccordionItem(batch));
            }
        });

        // Remove any on-screen items that are no longer in the API response
        document.querySelectorAll('.accordion-item[data-batch-id]').forEach(el => {
            if (!seenBatchIds.has(el.dataset.batchId)) {
                el.remove();
            }
        });
    }

    function fetchResultsData() {
        fetch('/api/dashboard/')
            .then(response => response.ok ? response.json() : Promise.reject('Network error'))
            .then(renderResults)
            .catch(error => {
                console.error('Error fetching results data:', error);
                if (loadingIndicator) loadingIndicator.style.display = 'none';
                accordionContainer.innerHTML = '<div class="alert alert-danger">Could not load search history.</div>';
            });
    }

    // --- Restart Job Functionality ---
    function restartJob(jobId) {
        const button = document.querySelector(`[data-job-id="${jobId}"]`);
        if (button) {
            button.disabled = true;
            button.innerHTML = '<i class="bi bi-hourglass-split"></i> Restarting...';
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
                // Show success message
                showAlert('success', `Job restarted successfully! Status: ${data.status}`);
                // Refresh the data to show updated status
                fetchResultsData();
            } else {
                throw new Error(data.error || 'Failed to restart job');
            }
        })
        .catch(error => {
            console.error('Error restarting job:', error);
            showAlert('danger', `Failed to restart job: ${error.message}`);
            // Reset button
            if (button) {
                button.disabled = false;
                button.innerHTML = '<i class="bi bi-arrow-clockwise"></i> Restart';
            }
        });
    }

    // Add event delegation for restart buttons
    document.addEventListener('click', function(e) {
        if (e.target.closest('.restart-job-btn')) {
            e.preventDefault();
            const jobId = e.target.closest('.restart-job-btn').dataset.jobId;
            if (confirm('Are you sure you want to restart this failed job? This will clear existing results and start fresh.')) {
                restartJob(jobId);
            }
        }
    });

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

    // Helper function to show alerts
    function showAlert(type, message) {
        // Remove existing alerts
        const existingAlerts = document.querySelectorAll('.alert');
        existingAlerts.forEach(alert => alert.remove());

        // Create new alert
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
        alertDiv.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        // Insert at the top of the page
        const container = document.querySelector('.card');
        container.insertBefore(alertDiv, container.firstChild);
        
        // Auto-dismiss after 5 seconds
        setTimeout(() => {
            if (alertDiv.parentNode) {
                alertDiv.remove();
            }
        }, 5000);
    }

    // --- Initial Load and Real-Time Polling ---
    fetchResultsData();
    setInterval(fetchResultsData, 8000); // Poll for live updates every 8 seconds
});