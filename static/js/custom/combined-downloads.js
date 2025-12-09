document.addEventListener('DOMContentLoaded', function() {
    const tbody = document.getElementById('combined-searches-tbody');
    
    function getStatusBadge(status) {
        const statuses = {
            'running': '<span class="badge bg-primary">Running</span>',
            'completed': '<span class="badge bg-success">Completed</span>', 
            'failed': '<span class="badge bg-danger">Failed</span>',
            'done': '<span class="badge bg-success">Done</span>',
            'COMPLETED': '<span class="badge bg-success">Completed</span>',
            'pending': '<span class="badge bg-warning">Pending</span>',
        };
        return statuses[status] || `<span class="badge bg-secondary">${status}</span>`;
    }
    
    function loadCombinedSearches() {
        fetch('/combined/api/searches/')
            .then(response => response.json())
            .then(data => {
                if (!data.searches || data.searches.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="7" class="text-center p-5 text-muted">No combined searches found.</td></tr>';
                    return;
                }
                
                let html = '';
                var num = 1
                data.searches.forEach(search => {
                    const createdDate = new Date(search.created_at).toLocaleString();
                    const canDownload = search.status === 'completed';
                    
                    html += `
                        <tr>
                            <td>${num}</td>
                            <td>${createdDate}</td>
                            <td>${getStatusBadge(search.status)}</td>
                            <td>${getStatusBadge(search.search_status)}</td>
                            <td>${getStatusBadge(search.gmb_status)}</td>
                            <td>${getStatusBadge(search.company_status)}</td>
                            <td>
                                ${canDownload ? 
                                    `<a href="/combined/api/download/${search.combined_id}/" class="btn btn-success btn-sm">
                                        <i class="bi bi-download me-1"></i> Download Xlsx
                                    </a>` :
                                    '<span class="text-muted">Processing...</span>'
                                }
                            </td>
                        </tr>
                    `;
                    num = num+1
                });
                
                tbody.innerHTML = html;
            })
            .catch(error => {
                console.error('Error loading combined searches:', error);
                tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger p-5">Error loading data</td></tr>';
            });
    }
    
    // Auto-refresh every 10 seconds
    loadCombinedSearches();
    setInterval(loadCombinedSearches, 10000);
});