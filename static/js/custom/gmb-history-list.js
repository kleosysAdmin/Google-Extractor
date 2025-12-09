document.addEventListener('DOMContentLoaded', function () {
    const accordionContainer = document.getElementById('results-accordion-container');
    const loadingIndicator = document.getElementById('loading-indicator');

    function getStatusBadge(status) {
        let badgeClass = 'bg-secondary';
        if (status === 'COMPLETED' || status === 'done') badgeClass = 'bg-success';
        else if (status === 'FAILED' || status === 'failed') badgeClass = 'bg-danger';
        else if (status === 'RUNNING' || status === 'running' || status === 'PENDING') badgeClass = 'bg-info text-dark';
        return `<span class="badge ${badgeClass} text-capitalize">${(status || '').replace('_', ' ')}</span>`;
    }

    function formatBytes(bytes) {
        if (!bytes || bytes === 0) return '0 Bytes';
        const k = 1024;
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${['Bytes', 'KB', 'MB', 'GB', 'TB'][i]}`;
    }

    function formatDate(dateString) {
        return new Date(dateString).toLocaleString();
    }

    /*
      Creates the complete HTML for a single accordion item, representing one batch.
      This version restores the button layout from your original file.
     */
    function createBatchAccordionItem(batch) {
        const isSingleJob = !batch.is_bulk;
        const title = isSingleJob ? batch.query : `Bulk Search (${batch.keywords ? batch.keywords.length : 0} keywords)`;
        const createdAt = formatDate(batch.created_at);
        const uniqueId = `collapse-${batch.id.toString().replace(/-/g, '')}`;

        const isCompleted = batch.status === 'COMPLETED';

        // For single jobs, we'll show View Details in the keyword list instead
        const detailButton = '';

        // "Download" button only appears for completed jobs
        const downloadButtonHtml = isCompleted ?
            `<button class="btn btn-sm btn-outline-success ms-2 download-batch-btn" data-batch-id="${batch.id}" title="Download CSV">
                <i class="bi bi-file-earmark-spreadsheet"></i> Export Batch
            </button>` : '';

        let jobsListHtml = '';
        if (isSingleJob) {
            // For SINGLE jobs, show View Details link in the list item
            const singleDetailLink = `<a class="btn btn-sm btn-outline-primary" href="/gmb/history/${batch.id}/">View Details</a>`;
            jobsListHtml = `
                <li class="list-group-item d-flex justify-content-between align-items-center">
                    <div>
                        <strong>Query:</strong> ${batch.query}
                        <div class="small text-muted">
                            <span>Results: ${batch.result_count || 0}</span> | <span>Storage: ${formatBytes(batch.storage_size)}</span>
                        </div>
                    </div>
                    <div>
                        ${singleDetailLink}
                    </div>
                </li>
            `;
        } else {
            // For BULK jobs, render expandable keyword status list (initially placeholder)
            jobsListHtml = `
                <li class="list-group-item">
                    <div class="d-flex justify-content-between align-items-center">
                        <div>
                            <strong>Keywords</strong>
                            <div class="small text-muted">Live status per keyword</div>
                        </div>
                        <button class="btn btn-sm btn-outline-secondary refresh-keywords-btn" data-bulk-job-uuid="${batch.job_unique_id || ''}">
                            <i class="bi bi-arrow-clockwise"></i> Refresh
                        </button>
                    </div>
                    <ul class="list-group mt-3 keyword-status-list" data-bulk-job-uuid="${batch.job_unique_id || ''}">
                        ${batch.keywords.map(k => `<li class="list-group-item d-flex justify-content-between align-items-center"><span>${k}</span><span class="badge bg-secondary">Pending</span></li>`).join('')}
                    </ul>
                </li>
            `;
        }

        return `
            <div class="accordion-item" data-batch-id="${batch.id}">
                <h2 class="accordion-header">
                    <button class="accordion-button collapsed" type="button" data-bs-toggle="collapse" data-bs-target="#${uniqueId}">
                        <div class="d-flex w-100 justify-content-between align-items-center pe-3">
                            <span class="fw-bold text-truncate" style="max-width: 60%;">${title}</span>
                            <div class="d-flex align-items-center">
                                <span class="d-none d-lg-block small text-muted me-3"><i class="bi bi-clock"></i> ${createdAt}</span>
                                <span class="me-3 batch-status">${getStatusBadge(batch.status)}</span>
                            </div>
                        </div>
                    </button>
                </h2>
                <div id="${uniqueId}" class="accordion-collapse collapse" data-bs-parent="#results-accordion-container" ${!isSingleJob ? `data-bulk-job-uuid="${batch.job_unique_id || ''}"` : ''}>
                    <div class="accordion-body">
                        <div class="d-flex justify-content-end align-items-center p-2 bg-light rounded-top mb-2">
                            ${!isSingleJob ? `<a class=\"btn btn-sm btn-outline-success\" href=\"/gmb/api/bulk-export/${batch.job_unique_id || ''}/\"><i class=\"bi bi-file-earmark-spreadsheet\"></i> Export Batch</a>` : ''}
                            ${isSingleJob ? downloadButtonHtml : ''}
                        </div>
                        <ul class="list-group list-group-flush">
                            ${jobsListHtml}
                        </ul>
                    </div>
                </div>
            </div>
        `;
    }

    /*
    Converts an array of lead objects into a CSV formatted string.
     */
    function convertToCSV(leads) {
        const headers = ["Name", "Address", "Phone Number", "Email", "Website", "Rating", "Keyword", "Scraped At"];
        const rows = leads.map(lead => [
            `"${(lead.business_leads_name || '').replace(/"/g, '""')}"`,
            `"${(lead.business_leads_address || '').replace(/"/g, '""')}"`,
            `"${lead.business_leads_phone_number || ''}"`,
            `"${lead.business_leads_email || ''}"`,
            `"${lead.business_leads_website || ''}"`,
            `"${lead.business_leads_rating || ''}"`,
            `"${(lead.business_leads_keyword || '').replace(/"/g, '""')}"`,
            `"${lead.business_leads_created_at || ''}"`
        ].join(','));
        return [headers.join(','), ...rows].join('\n');
    }

    /*
     Triggers a browser download for the given CSV content.
     */
    function downloadCSV(csvContent, filename) {
        const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement('a');
        const url = URL.createObjectURL(blob);
        link.setAttribute('href', url);
        link.setAttribute('download', filename);
        link.style.visibility = 'hidden';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    }

    /*
     Handles download button click for a batch.
     */
    async function handleDownloadClick(button, batchId, query) {
        const originalButtonHtml = button.innerHTML;
        button.disabled = true;
        button.innerHTML = '<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span>';

        try {
            const response = await fetch(`/gmb/api/search-history/${batchId}/download/`);
            if (!response.ok) throw new Error('Could not fetch lead data for download.');
            const leads = await response.json();
            if (leads.length === 0) {
                alert('No leads found to download for this search.');
                return;
            }
            const csvContent = convertToCSV(leads);
            const filename = `GMB_Leads_${query.replace(/\s+/g, '_')}_${batchId}.csv`;
            downloadCSV(csvContent, filename);
        } catch (error) {
            console.error('Download error:', error);
            alert(`Download failed: ${error.message}`);
        } finally {
            button.disabled = false;
            button.innerHTML = originalButtonHtml;
        }
    }

    /*
    Transforms API data to match the accordion format.
     */
    function transformApiData(apiData) {
        return apiData.map(item => ({
            id: item.id,
            query: item.query,
            keywords: item.keywords || [item.query],
            status: item.status,
            created_at: item.created_at,
            storage_size: item.storage_size,
            result_count: item.result_count,
            is_bulk: item.is_bulk,
            job_unique_id: item.job_unique_id || null
        }));
    }

    /*
    Renders the accordion. Updates existing items and adds new ones to the top.
     */
    function renderResults(batches) {
        if (loadingIndicator) loadingIndicator.style.display = 'none';

        if (batches.length === 0) {
            accordionContainer.innerHTML = `<div class="text-center p-5"><p class="text-muted">No GMB search jobs found.</p></div>`;
            return;
        }

        const seenBatchIds = new Set(batches.map(b => String(b.id)));
        const newBatchesHtml = [];

        // First, update existing items and identify new ones
        batches.forEach(batch => {
            let element = accordionContainer.querySelector(`[data-batch-id="${batch.id}"]`);

            if (element) {
                // --- UPDATE IN-PLACE ---
                const statusEl = element.querySelector('.batch-status');
                const currentStatusText = statusEl ? statusEl.textContent.trim().toUpperCase() : '';
                const newStatusText = batch.status.replace('_', ' ');

                // If status changes from running to completed, re-render the whole item to show buttons
                if (currentStatusText !== newStatusText && batch.status === 'COMPLETED') {
                    element.outerHTML = createBatchAccordionItem(batch);
                } else if (statusEl) {
                    // Otherwise, just update the badge
                    statusEl.innerHTML = getStatusBadge(batch.status);
                }
            } else {
                // --- THIS IS A NEW ITEM ---
                // Don't insert it yet, just prepare the HTML
                newBatchesHtml.push(createBatchAccordionItem(batch));
            }
        });

        // Now, prepend all new items at once to the top.
        // Since the `batches` array is sorted newest-first, `newBatchesHtml` is also correctly sorted.
        if (newBatchesHtml.length > 0) {
            accordionContainer.insertAdjacentHTML('afterbegin', newBatchesHtml.join(''));
        }

        // Finally, clean up any old items that are no longer in the API response
        accordionContainer.querySelectorAll('.accordion-item[data-batch-id]').forEach(el => {
            if (!seenBatchIds.has(el.dataset.batchId)) {
                el.remove();
            }
        });
    }

    function fetchResultsData() {
        fetch('/gmb/api/search-history/')
            .then(response => response.ok ? response.json() : Promise.reject('Network error'))
            .then(transformApiData)
            .then(renderResults)
            .catch(error => {
                console.error('Error fetching GMB results data:', error);
                if (loadingIndicator) loadingIndicator.style.display = 'none';
                accordionContainer.innerHTML = '<div class="alert alert-danger">Could not load GMB search history.</div>';
            });
    }

    async function fetchBulkKeywordStatuses(bulkJobUuid) {
        if (!bulkJobUuid) return null;
        const res = await fetch(`/gmb/api/bulk-detail/${bulkJobUuid}/`);
        if (!res.ok) return null;
        return res.json();
    }

    function updateKeywordStatusList(containerEl, data) {
        if (!data || !Array.isArray(data.items)) return;
        const list = containerEl.querySelector(`.keyword-status-list[data-bulk-job-uuid="${data.job_id}"]`);
        if (!list) return;
        const badgeFor = (status) => {
            if (status === 'COMPLETED') return '<span class="badge bg-success">Completed</span>';
            if (status === 'FAILED') return '<span class="badge bg-danger">Failed</span>';
            if (status === 'RUNNING' || status === 'PENDING') return '<span class="badge bg-info text-dark">Running</span>';
            if (status === 'NOT_FOUND') return '<span class="badge bg-secondary">Queued</span>';
            return `<span class="badge bg-secondary">${status || 'Pending'}</span>`;
        };
        list.innerHTML = data.items.map(it => {
            // Enable View Details if a history ID exists
            const detailsLink = it.search_history_id
                ? `<a class="btn btn-sm btn-outline-primary ms-2" href="/gmb/history/${it.search_history_id}/">View Details</a>`
                : `<span class="btn btn-sm btn-outline-secondary ms-2 disabled" title="Details not available yet">View Details</span>`;
            return `
            <li class="list-group-item d-flex justify-content-between align-items-center">
                <span>${it.keyword}</span>
                <div class="d-flex align-items-center">
                    ${badgeFor(it.status)}
                    ${detailsLink}
                </div>
            </li>`;
        }).join('');
    }

    // On accordion show, if bulk, fetch per-keyword statuses immediately
    accordionContainer.addEventListener('shown.bs.collapse', async function (event) {
        const collapseEl = event.target;
        const bulkUuid = collapseEl.getAttribute('data-bulk-job-uuid');
        if (!bulkUuid) return;
        const data = await fetchBulkKeywordStatuses(bulkUuid);
        updateKeywordStatusList(collapseEl, data);
    });

    // Manual refresh button
    accordionContainer.addEventListener('click', async function (event) {
        const btn = event.target.closest('.refresh-keywords-btn');
        if (!btn) return;
        const bulkUuid = btn.getAttribute('data-bulk-job-uuid');
        const collapseEl = btn.closest('.accordion-collapse');
        const data = await fetchBulkKeywordStatuses(bulkUuid);
        updateKeywordStatusList(collapseEl, data);
    });

    // Periodically refresh open bulk panels
    setInterval(async () => {
        document.querySelectorAll('#results-accordion-container .accordion-collapse.show[data-bulk-job-uuid]')
            .forEach(async (openEl) => {
                const bulkUuid = openEl.getAttribute('data-bulk-job-uuid');
                const data = await fetchBulkKeywordStatuses(bulkUuid);
                updateKeywordStatusList(openEl, data);
            });
    }, 8000);

    // Event delegation for download buttons
    accordionContainer.addEventListener('click', function (event) {
        const downloadButton = event.target.closest('.download-batch-btn');
        if (downloadButton) {
            const batchId = downloadButton.dataset.batchId;
            const batchElement = downloadButton.closest('.accordion-item');
            const batchTitle = batchElement.querySelector('.fw-bold').textContent;
            handleDownloadClick(downloadButton, batchId, batchTitle);
        }
    });

    // Initial Load and Real-Time Polling
    fetchResultsData();
    setInterval(fetchResultsData, 8000); // Poll for live updates every 8 seconds
});