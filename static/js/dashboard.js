/**
 * IDVault Dashboard JavaScript
 * Common dashboard functionality for all user types
 */

class IDVaultDashboard {
    constructor() {
        this.charts = {};
        this.refreshInterval = null;
        this.notificationQueue = [];
        
        this.init();
    }
    
    init() {
        this.setupEventListeners();
        this.initializeCharts();
        this.setupAutoRefresh();
        this.initializeNotifications();
        this.setupKeyboardShortcuts();
        this.initializeTooltips();
    }
    
    setupEventListeners() {
        // Global event listeners
        document.addEventListener('DOMContentLoaded', () => {
            this.onDOMReady();
        });
        
        // Visibility change for auto-refresh
        document.addEventListener('visibilitychange', () => {
            this.handleVisibilityChange();
        });
        
        // Window resize for chart responsiveness
        window.addEventListener('resize', debounce(() => {
            this.handleWindowResize();
        }, 250));
        
        // Connection status monitoring
        window.addEventListener('online', () => {
            this.showConnectionStatus('online');
        });
        
        window.addEventListener('offline', () => {
            this.showConnectionStatus('offline');
        });
    }
    
    onDOMReady() {
        // Initialize common dashboard components
        this.initializeCounters();
        this.initializeSearchFilters();
        this.initializeTableSorting();
        this.initializeCopyButtons();
        this.initializeConfirmButtons();
        
        // Show loading complete
        this.hideGlobalLoading();
    }
    
    // Chart Management
    initializeCharts() {
        // Certificate trend chart
        const certificateChart = document.getElementById('certificateChart');
        if (certificateChart) {
            this.initializeCertificateChart(certificateChart);
        }
        
        // Status distribution chart
        const statusChart = document.getElementById('statusChart');
        if (statusChart) {
            this.initializeStatusChart(statusChart);
        }
        
        // Institution chart
        const institutionChart = document.getElementById('institutionChart');
        if (institutionChart) {
            this.initializeInstitutionChart(institutionChart);
        }
        
        // User activity chart
        const activityChart = document.getElementById('activityChart');
        if (activityChart) {
            this.initializeActivityChart(activityChart);
        }
    }
    
    initializeCertificateChart(canvas) {
        const ctx = canvas.getContext('2d');
        
        // Get data from data attributes or global variables
        const chartData = this.getChartData('certificate-trend');
        
        this.charts.certificate = new Chart(ctx, {
            type: 'line',
            data: {
                labels: chartData.labels || this.generateDateLabels(30),
                datasets: [{
                    label: 'Certificates Issued',
                    data: chartData.data || this.generateTrendData(30),
                    borderColor: 'rgb(13, 110, 253)',
                    backgroundColor: 'rgba(13, 110, 253, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    },
                    tooltip: {
                        mode: 'index',
                        intersect: false,
                        backgroundColor: 'rgba(0, 0, 0, 0.8)',
                        titleColor: 'white',
                        bodyColor: 'white',
                        borderColor: 'rgba(13, 110, 253, 0.5)',
                        borderWidth: 1
                    }
                },
                scales: {
                    x: {
                        display: true,
                        grid: {
                            display: false
                        }
                    },
                    y: {
                        display: true,
                        beginAtZero: true,
                        ticks: {
                            stepSize: 1
                        },
                        grid: {
                            color: 'rgba(0, 0, 0, 0.1)'
                        }
                    }
                },
                interaction: {
                    intersect: false,
                    mode: 'index'
                }
            }
        });
    }
    
    initializeStatusChart(canvas) {
        const ctx = canvas.getContext('2d');
        const chartData = this.getChartData('status-distribution');
        
        this.charts.status = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: chartData.labels || ['Valid', 'Expired', 'Revoked'],
                datasets: [{
                    data: chartData.data || [70, 20, 10],
                    backgroundColor: [
                        'rgba(25, 135, 84, 0.8)',   // Success green
                        'rgba(255, 193, 7, 0.8)',   // Warning yellow
                        'rgba(220, 53, 69, 0.8)'    // Danger red
                    ],
                    borderColor: [
                        'rgba(25, 135, 84, 1)',
                        'rgba(255, 193, 7, 1)',
                        'rgba(220, 53, 69, 1)'
                    ],
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            padding: 20,
                            usePointStyle: true
                        }
                    },
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                const label = context.label || '';
                                const value = context.parsed || 0;
                                const total = context.dataset.data.reduce((a, b) => a + b, 0);
                                const percentage = ((value / total) * 100).toFixed(1);
                                return `${label}: ${value} (${percentage}%)`;
                            }
                        }
                    }
                }
            }
        });
    }
    
    initializeInstitutionChart(canvas) {
        const ctx = canvas.getContext('2d');
        const chartData = this.getChartData('institution-status');
        
        this.charts.institution = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: chartData.labels || ['Approved', 'Pending'],
                datasets: [{
                    label: 'Institutions',
                    data: chartData.data || [15, 3],
                    backgroundColor: [
                        'rgba(25, 135, 84, 0.8)',
                        'rgba(255, 193, 7, 0.8)'
                    ],
                    borderColor: [
                        'rgba(25, 135, 84, 1)',
                        'rgba(255, 193, 7, 1)'
                    ],
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            stepSize: 1
                        }
                    }
                }
            }
        });
    }
    
    initializeActivityChart(canvas) {
        const ctx = canvas.getContext('2d');
        const chartData = this.getChartData('user-activity');
        
        this.charts.activity = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: chartData.labels || this.generateHourLabels(),
                datasets: [{
                    label: 'Activity',
                    data: chartData.data || this.generateActivityData(24),
                    backgroundColor: 'rgba(13, 202, 240, 0.6)',
                    borderColor: 'rgba(13, 202, 240, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true
                    }
                }
            }
        });
    }
    
    // Counter Animations
    initializeCounters() {
        const counters = document.querySelectorAll('[data-count]');
        counters.forEach(counter => {
            this.animateCounter(counter);
        });
    }
    
    animateCounter(element) {
        const target = parseInt(element.getAttribute('data-count')) || parseInt(element.textContent);
        const duration = 2000;
        const increment = target / (duration / 16);
        let current = 0;
        
        const timer = setInterval(() => {
            current += increment;
            if (current >= target) {
                current = target;
                clearInterval(timer);
            }
            element.textContent = Math.floor(current);
        }, 16);
    }
    
    // Search and Filter Management
    initializeSearchFilters() {
        const searchInputs = document.querySelectorAll('[data-search-target]');
        searchInputs.forEach(input => {
            input.addEventListener('input', debounce((e) => {
                this.handleSearch(e.target);
            }, 300));
        });
        
        const filterSelects = document.querySelectorAll('[data-filter-target]');
        filterSelects.forEach(select => {
            select.addEventListener('change', (e) => {
                this.handleFilter(e.target);
            });
        });
    }
    
    handleSearch(input) {
        const target = input.getAttribute('data-search-target');
        const searchTerm = input.value.toLowerCase();
        const targetElements = document.querySelectorAll(target);
        
        targetElements.forEach(element => {
            const text = element.textContent.toLowerCase();
            const shouldShow = text.includes(searchTerm);
            element.style.display = shouldShow ? '' : 'none';
        });
        
        this.updateSearchResults(targetElements, searchTerm);
    }
    
    handleFilter(select) {
        const target = select.getAttribute('data-filter-target');
        const filterValue = select.value;
        const targetElements = document.querySelectorAll(target);
        
        targetElements.forEach(element => {
            if (!filterValue) {
                element.style.display = '';
                return;
            }
            
            const elementValue = element.getAttribute('data-filter-value');
            const shouldShow = elementValue === filterValue;
            element.style.display = shouldShow ? '' : 'none';
        });
    }
    
    updateSearchResults(elements, searchTerm) {
        const visibleCount = Array.from(elements).filter(el => 
            el.style.display !== 'none'
        ).length;
        
        // Update results counter if exists
        const resultsCounter = document.querySelector('[data-results-count]');
        if (resultsCounter) {
            resultsCounter.textContent = visibleCount;
        }
        
        // Show no results message if needed
        this.toggleNoResultsMessage(visibleCount === 0 && searchTerm);
    }
    
    toggleNoResultsMessage(show) {
        let noResultsMsg = document.getElementById('no-results-message');
        
        if (show && !noResultsMsg) {
            noResultsMsg = document.createElement('div');
            noResultsMsg.id = 'no-results-message';
            noResultsMsg.className = 'alert alert-info text-center mt-3';
            noResultsMsg.innerHTML = `
                <i class="fas fa-search me-2"></i>
                No results found for your search criteria.
            `;
            
            const container = document.querySelector('.search-results-container') || 
                            document.querySelector('.table-responsive') ||
                            document.querySelector('.card-body');
            if (container) {
                container.appendChild(noResultsMsg);
            }
        } else if (!show && noResultsMsg) {
            noResultsMsg.remove();
        }
    }
    
    // Table Sorting
    initializeTableSorting() {
        const sortableHeaders = document.querySelectorAll('[data-sort]');
        sortableHeaders.forEach(header => {
            header.style.cursor = 'pointer';
            header.addEventListener('click', () => {
                this.handleTableSort(header);
            });
            
            // Add sort indicator
            if (!header.querySelector('.sort-indicator')) {
                const indicator = document.createElement('span');
                indicator.className = 'sort-indicator ms-1';
                indicator.innerHTML = '<i class="fas fa-sort text-muted"></i>';
                header.appendChild(indicator);
            }
        });
    }
    
    handleTableSort(header) {
        const column = header.getAttribute('data-sort');
        const table = header.closest('table');
        const tbody = table.querySelector('tbody');
        const rows = Array.from(tbody.querySelectorAll('tr'));
        
        const currentDirection = header.getAttribute('data-sort-direction') || 'asc';
        const newDirection = currentDirection === 'asc' ? 'desc' : 'asc';
        
        // Clear other sort indicators
        table.querySelectorAll('[data-sort]').forEach(h => {
            h.setAttribute('data-sort-direction', '');
            const indicator = h.querySelector('.sort-indicator i');
            if (indicator) {
                indicator.className = 'fas fa-sort text-muted';
            }
        });
        
        // Set current sort indicator
        header.setAttribute('data-sort-direction', newDirection);
        const indicator = header.querySelector('.sort-indicator i');
        if (indicator) {
            indicator.className = `fas fa-sort-${newDirection === 'asc' ? 'up' : 'down'} text-primary`;
        }
        
        // Sort rows
        rows.sort((a, b) => {
            const aValue = this.getCellValue(a, column);
            const bValue = this.getCellValue(b, column);
            
            if (newDirection === 'asc') {
                return aValue.localeCompare(bValue, undefined, { numeric: true });
            } else {
                return bValue.localeCompare(aValue, undefined, { numeric: true });
            }
        });
        
        // Reappend sorted rows
        rows.forEach(row => tbody.appendChild(row));
    }
    
    getCellValue(row, column) {
        const cell = row.querySelector(`[data-sort-value="${column}"]`) ||
                    row.cells[parseInt(column)] ||
                    row.querySelector(`td:nth-child(${parseInt(column) + 1})`);
        
        return cell ? cell.textContent.trim() : '';
    }
    
    // Copy to Clipboard
    initializeCopyButtons() {
        const copyButtons = document.querySelectorAll('[data-copy]');
        copyButtons.forEach(button => {
            button.addEventListener('click', (e) => {
                e.preventDefault();
                this.handleCopy(button);
            });
        });
    }
    
    async handleCopy(button) {
        const textToCopy = button.getAttribute('data-copy') || 
                          button.previousElementSibling?.value ||
                          button.parentElement.querySelector('input')?.value;
        
        if (!textToCopy) return;
        
        try {
            await navigator.clipboard.writeText(textToCopy);
            this.showCopySuccess(button);
        } catch (err) {
            this.showCopyFallback(textToCopy);
        }
    }
    
    showCopySuccess(button) {
        const originalIcon = button.querySelector('i');
        const originalClass = originalIcon.className;
        
        originalIcon.className = 'fas fa-check text-success';
        button.classList.add('btn-success');
        button.classList.remove('btn-outline-secondary');
        
        setTimeout(() => {
            originalIcon.className = originalClass;
            button.classList.remove('btn-success');
            button.classList.add('btn-outline-secondary');
        }, 2000);
        
        this.showToast('Copied to clipboard!', 'success');
    }
    
    showCopyFallback(text) {
        const result = prompt('Copy this text:', text);
        if (result !== null) {
            this.showToast('Text selected for copying', 'info');
        }
    }
    
    // Confirmation Dialogs
    initializeConfirmButtons() {
        const confirmButtons = document.querySelectorAll('[data-confirm]');
        confirmButtons.forEach(button => {
            button.addEventListener('click', (e) => {
                const message = button.getAttribute('data-confirm');
                if (!confirm(message)) {
                    e.preventDefault();
                    return false;
                }
            });
        });
    }
    
    // Auto Refresh
    setupAutoRefresh() {
        const refreshInterval = this.getRefreshInterval();
        if (refreshInterval > 0) {
            this.refreshInterval = setInterval(() => {
                if (document.visibilityState === 'visible') {
                    this.performAutoRefresh();
                }
            }, refreshInterval);
        }
    }
    
    getRefreshInterval() {
        // Get refresh interval from meta tag or data attribute
        const metaRefresh = document.querySelector('meta[name="refresh-interval"]');
        if (metaRefresh) {
            return parseInt(metaRefresh.content) * 1000;
        }
        
        const bodyRefresh = document.body.getAttribute('data-refresh-interval');
        if (bodyRefresh) {
            return parseInt(bodyRefresh) * 1000;
        }
        
        // Default: 5 minutes for dashboards
        if (window.location.pathname.includes('dashboard')) {
            return 300000; // 5 minutes
        }
        
        return 0; // No auto refresh
    }
    
    performAutoRefresh() {
        // Update charts with new data
        this.refreshCharts();
        
        // Update counters
        this.refreshCounters();
        
        // Show refresh indicator
        this.showRefreshIndicator();
    }
    
    refreshCharts() {
        Object.keys(this.charts).forEach(chartKey => {
            const chart = this.charts[chartKey];
            if (chart) {
                // In a real implementation, you would fetch new data
                // For now, we'll simulate data updates
                this.updateChartData(chart, chartKey);
            }
        });
    }
    
    updateChartData(chart, chartType) {
        // This would typically fetch new data from the server
        // For now, we'll simulate minor updates
        if (chartType === 'certificate' && chart.data.datasets[0]) {
            const data = chart.data.datasets[0].data;
            const lastValue = data[data.length - 1] || 0;
            const newValue = lastValue + Math.floor(Math.random() * 3);
            
            // Add new data point and remove oldest if we have too many
            data.push(newValue);
            if (data.length > 30) {
                data.shift();
                chart.data.labels.shift();
                chart.data.labels.push(new Date().toLocaleDateString());
            }
            
            chart.update('none');
        }
    }
    
    refreshCounters() {
        const counters = document.querySelectorAll('[data-auto-refresh="true"]');
        counters.forEach(counter => {
            // In a real implementation, this would fetch new values
            // For now, we'll simulate small increments
            const currentValue = parseInt(counter.textContent);
            const increment = Math.floor(Math.random() * 2);
            if (increment > 0) {
                counter.textContent = currentValue + increment;
                this.highlightUpdate(counter);
            }
        });
    }
    
    highlightUpdate(element) {
        element.classList.add('text-success');
        setTimeout(() => {
            element.classList.remove('text-success');
        }, 1500);
    }
    
    showRefreshIndicator() {
        const indicator = document.getElementById('refresh-indicator') || this.createRefreshIndicator();
        indicator.style.display = 'block';
        indicator.classList.add('fade-in');
        
        setTimeout(() => {
            indicator.style.display = 'none';
            indicator.classList.remove('fade-in');
        }, 2000);
    }
    
    createRefreshIndicator() {
        const indicator = document.createElement('div');
        indicator.id = 'refresh-indicator';
        indicator.className = 'position-fixed top-0 end-0 m-3 alert alert-info';
        indicator.style.display = 'none';
        indicator.style.zIndex = '1060';
        indicator.innerHTML = `
            <i class="fas fa-sync-alt fa-spin me-2"></i>
            Dashboard updated
        `;
        document.body.appendChild(indicator);
        return indicator;
    }
    
    // Notifications
    initializeNotifications() {
        this.checkForNotifications();
        
        // Check for new notifications periodically
        setInterval(() => {
            this.checkForNotifications();
        }, 60000); // Every minute
    }
    
    checkForNotifications() {
        // In a real implementation, this would check with the server
        // For now, we'll simulate based on page content
        this.checkLowLimits();
        this.checkPendingApprovals();
        this.checkExpiredCertificates();
    }
    
    checkLowLimits() {
        const limitWarnings = document.querySelectorAll('[data-limit-warning]');
        limitWarnings.forEach(warning => {
            const threshold = parseInt(warning.getAttribute('data-limit-warning'));
            const current = parseInt(warning.textContent);
            
            if (current <= threshold && !warning.hasAttribute('data-notified')) {
                this.showNotification('warning', `Low limit warning: ${current} remaining`, 'fas fa-exclamation-triangle');
                warning.setAttribute('data-notified', 'true');
            }
        });
    }
    
    checkPendingApprovals() {
        const pendingBadges = document.querySelectorAll('.badge:contains("Pending")');
        if (pendingBadges.length > 0 && !sessionStorage.getItem('pending-notified')) {
            this.showNotification('info', `${pendingBadges.length} items pending approval`, 'fas fa-clock');
            sessionStorage.setItem('pending-notified', 'true');
        }
    }
    
    checkExpiredCertificates() {
        const expiredBadges = document.querySelectorAll('.badge:contains("Expired")');
        if (expiredBadges.length > 0 && !sessionStorage.getItem('expired-notified')) {
            this.showNotification('warning', `${expiredBadges.length} certificates have expired`, 'fas fa-calendar-times');
            sessionStorage.setItem('expired-notified', 'true');
        }
    }
    
    showNotification(type, message, icon = 'fas fa-info-circle') {
        const notification = {
            id: Date.now(),
            type: type,
            message: message,
            icon: icon,
            timestamp: new Date()
        };
        
        this.notificationQueue.push(notification);
        this.displayNotification(notification);
    }
    
    displayNotification(notification) {
        const container = this.getNotificationContainer();
        
        const notificationElement = document.createElement('div');
        notificationElement.className = `alert alert-${notification.type} alert-dismissible fade show`;
        notificationElement.style.minWidth = '300px';
        notificationElement.innerHTML = `
            <i class="${notification.icon} me-2"></i>
            ${notification.message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        container.appendChild(notificationElement);
        
        // Auto-dismiss after 5 seconds
        setTimeout(() => {
            if (notificationElement.parentNode) {
                const alert = new bootstrap.Alert(notificationElement);
                alert.close();
            }
        }, 5000);
    }
    
    getNotificationContainer() {
        let container = document.getElementById('notification-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'notification-container';
            container.className = 'position-fixed top-0 end-0 p-3';
            container.style.zIndex = '1070';
            document.body.appendChild(container);
        }
        return container;
    }
    
    // Keyboard Shortcuts
    setupKeyboardShortcuts() {
        document.addEventListener('keydown', (e) => {
            // Ctrl/Cmd + R for refresh
            if ((e.ctrlKey || e.metaKey) && e.key === 'r') {
                e.preventDefault();
                this.performAutoRefresh();
                this.showToast('Dashboard refreshed', 'info');
            }
            
            // Ctrl/Cmd + F for search
            if ((e.ctrlKey || e.metaKey) && e.key === 'f') {
                const searchInput = document.querySelector('[data-search-target]');
                if (searchInput) {
                    e.preventDefault();
                    searchInput.focus();
                }
            }
            
            // Escape to clear search
            if (e.key === 'Escape') {
                const searchInputs = document.querySelectorAll('[data-search-target]');
                searchInputs.forEach(input => {
                    if (input.value) {
                        input.value = '';
                        input.dispatchEvent(new Event('input'));
                    }
                });
            }
        });
    }
    
    // Tooltips
    initializeTooltips() {
        const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
        tooltipTriggerList.map(function (tooltipTriggerEl) {
            return new bootstrap.Tooltip(tooltipTriggerEl);
        });
    }
    
    // Utility Methods
    handleVisibilityChange() {
        if (document.visibilityState === 'visible') {
            // Resume auto-refresh when page becomes visible
            if (!this.refreshInterval && this.getRefreshInterval() > 0) {
                this.setupAutoRefresh();
            }
        } else {
            // Pause auto-refresh when page is hidden
            if (this.refreshInterval) {
                clearInterval(this.refreshInterval);
                this.refreshInterval = null;
            }
        }
    }
    
    handleWindowResize() {
        // Resize charts
        Object.values(this.charts).forEach(chart => {
            if (chart && typeof chart.resize === 'function') {
                chart.resize();
            }
        });
    }
    
    hideGlobalLoading() {
        const loadingOverlay = document.getElementById('global-loading');
        if (loadingOverlay) {
            loadingOverlay.style.display = 'none';
        }
        
        // Show main content
        const mainContent = document.querySelector('main');
        if (mainContent) {
            mainContent.style.opacity = '1';
        }
    }
    
    showConnectionStatus(status) {
        const statusElement = document.getElementById('connection-status') || this.createConnectionStatus();
        
        if (status === 'online') {
            statusElement.className = 'alert alert-success position-fixed bottom-0 start-0 m-3';
            statusElement.innerHTML = '<i class="fas fa-wifi me-2"></i>Connection restored';
            setTimeout(() => statusElement.style.display = 'none', 3000);
        } else {
            statusElement.className = 'alert alert-danger position-fixed bottom-0 start-0 m-3';
            statusElement.innerHTML = '<i class="fas fa-wifi-slash me-2"></i>Connection lost';
            statusElement.style.display = 'block';
        }
    }
    
    createConnectionStatus() {
        const element = document.createElement('div');
        element.id = 'connection-status';
        element.style.zIndex = '1070';
        element.style.display = 'none';
        document.body.appendChild(element);
        return element;
    }
    
    showToast(message, type = 'info', duration = 3000) {
        const toast = document.createElement('div');
        toast.className = `toast show position-fixed top-0 end-0 m-3 text-bg-${type}`;
        toast.style.zIndex = '1070';
        toast.innerHTML = `
            <div class="toast-body">
                ${message}
            </div>
        `;
        
        document.body.appendChild(toast);
        
        setTimeout(() => {
            toast.remove();
        }, duration);
    }
    
    getChartData(chartType) {
        // Try to get data from various sources
        const dataElement = document.querySelector(`[data-chart="${chartType}"]`);
        if (dataElement) {
            try {
                return JSON.parse(dataElement.textContent);
            } catch (e) {
                console.warn('Failed to parse chart data:', e);
            }
        }
        
        // Try global variables
        if (window.chartData && window.chartData[chartType]) {
            return window.chartData[chartType];
        }
        
        // Return empty data structure
        return { labels: [], data: [] };
    }
    
    generateDateLabels(days) {
        const labels = [];
        for (let i = days - 1; i >= 0; i--) {
            const date = new Date();
            date.setDate(date.getDate() - i);
            labels.push(date.toLocaleDateString());
        }
        return labels;
    }
    
    generateHourLabels() {
        const labels = [];
        for (let i = 0; i < 24; i++) {
            labels.push(`${i.toString().padStart(2, '0')}:00`);
        }
        return labels;
    }
    
    generateTrendData(points) {
        const data = [];
        for (let i = 0; i < points; i++) {
            data.push(Math.floor(Math.random() * 10));
        }
        return data;
    }
    
    generateActivityData(hours) {
        const data = [];
        for (let i = 0; i < hours; i++) {
            // Simulate higher activity during business hours
            const isBusinessHour = i >= 9 && i <= 17;
            const base = isBusinessHour ? 10 : 2;
            data.push(Math.floor(Math.random() * base) + 1);
        }
        return data;
    }
    
    // Public API methods
    refreshDashboard() {
        this.performAutoRefresh();
    }
    
    updateChart(chartId, newData) {
        const chart = this.charts[chartId];
        if (chart && newData) {
            chart.data = newData;
            chart.update();
        }
    }
    
    addNotification(type, message, icon) {
        this.showNotification(type, message, icon);
    }
    
    destroy() {
        // Clean up intervals and event listeners
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }
        
        // Destroy charts
        Object.values(this.charts).forEach(chart => {
            if (chart && typeof chart.destroy === 'function') {
                chart.destroy();
            }
        });
        
        // Remove event listeners would go here in a more complex implementation
    }
}

// Utility Functions
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Initialize dashboard when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    window.idvaultDashboard = new IDVaultDashboard();
});

// Export for module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = IDVaultDashboard;
}
