class QRScanner {
    constructor() {
        this.video = document.getElementById('qr-video');
        this.canvas = document.getElementById('qr-canvas');
        this.startButton = document.getElementById('start-scanner');
        this.stopButton = document.getElementById('stop-scanner');
        this.statusDiv = document.getElementById('scanner-status');
        this.placeholder = document.getElementById('scanner-placeholder');
        
        this.stream = null;
        this.scanning = false;
        this.scanInterval = null;
        
        this.init();
    }
    
    init() {
        if (this.startButton) {
            this.startButton.addEventListener('click', () => this.startScanning());
        }
        
        if (this.stopButton) {
            this.stopButton.addEventListener('click', () => this.stopScanning());
        }
        
        // Check if camera is available
        this.checkCameraAvailability();
    }
    
    async checkCameraAvailability() {
        try {
            const devices = await navigator.mediaDevices.enumerateDevices();
            const videoDevices = devices.filter(device => device.kind === 'videoinput');
            
            if (videoDevices.length === 0) {
                this.showStatus('No camera found on this device', 'warning');
                this.startButton.disabled = true;
            }
        } catch (error) {
            this.showStatus('Camera access not supported', 'danger');
            this.startButton.disabled = true;
        }
    }
    
    async startScanning() {
        try {
            this.showStatus('Starting camera...', 'info');
            
            this.stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    facingMode: 'environment', // Use back camera on mobile
                    width: { ideal: 1280 },
                    height: { ideal: 720 }
                }
            });
            
            this.video.srcObject = this.stream;
            this.video.play();
            
            this.video.addEventListener('loadedmetadata', () => {
                this.canvas.width = this.video.videoWidth;
                this.canvas.height = this.video.videoHeight;
                
                this.placeholder.style.display = 'none';
                this.video.style.display = 'block';
                this.startButton.style.display = 'none';
                this.stopButton.style.display = 'block';
                
                this.scanning = true;
                this.showStatus('Camera active. Point at QR code to scan...', 'success');
                
                // Start scanning for QR codes
                this.scanInterval = setInterval(() => this.scanForQR(), 500);
            });
            
        } catch (error) {
            console.error('Error starting scanner:', error);
            this.showStatus('Failed to access camera. Please check permissions.', 'danger');
        }
    }
    
    stopScanning() {
        this.scanning = false;
        
        if (this.scanInterval) {
            clearInterval(this.scanInterval);
            this.scanInterval = null;
        }
        
        if (this.stream) {
            this.stream.getTracks().forEach(track => track.stop());
            this.stream = null;
        }
        
        this.video.style.display = 'none';
        this.placeholder.style.display = 'block';
        this.startButton.style.display = 'block';
        this.stopButton.style.display = 'none';
        
        this.showStatus('Scanner stopped', 'secondary');
    }
    
    scanForQR() {
        if (!this.scanning || !this.video.readyState === this.video.HAVE_ENOUGH_DATA) {
            return;
        }
        
        const context = this.canvas.getContext('2d');
        context.drawImage(this.video, 0, 0, this.canvas.width, this.canvas.height);
        
        const imageData = context.getImageData(0, 0, this.canvas.width, this.canvas.height);
        
        // Use jsQR library to detect QR codes
        if (typeof jsQR !== 'undefined') {
            const code = jsQR(imageData.data, imageData.width, imageData.height);
            
            if (code) {
                this.onQRDetected(code.data);
            }
        } else {
            console.warn('jsQR library not loaded');
        }
    }
    
    onQRDetected(data) {
        this.stopScanning();
        this.showStatus('QR code detected!', 'success');
        
        // Extract certificate code from QR data
        const certificateCode = this.extractCertificateCode(data);
        
        if (certificateCode) {
            this.showStatus('Certificate code found: ' + certificateCode, 'success');
            this.submitVerification(certificateCode);
        } else {
            this.showStatus('QR code does not contain a valid certificate code', 'warning');
        }
    }
    
    extractCertificateCode(qrData) {
        // Try to extract certificate code from various QR data formats
        
        // Format 1: Direct certificate code
        const directCodeMatch = qrData.match(/^[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$/);
        if (directCodeMatch) {
            return directCodeMatch[0];
        }
        
        // Format 2: URL with code parameter
        try {
            const url = new URL(qrData);
            const codeParam = url.searchParams.get('code');
            if (codeParam && codeParam.match(/^[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$/)) {
                return codeParam;
            }
        } catch (e) {
            // Not a valid URL
        }
        
        // Format 3: JSON data
        try {
            const jsonData = JSON.parse(qrData);
            if (jsonData.code && jsonData.code.match(/^[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$/)) {
                return jsonData.code;
            }
        } catch (e) {
            // Not valid JSON
        }
        
        // Format 4: Extract from any text containing the pattern
        const embeddedCodeMatch = qrData.match(/[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}/);
        if (embeddedCodeMatch) {
            return embeddedCodeMatch[0];
        }
        
        return null;
    }
    
    submitVerification(certificateCode) {
        // Fill the manual input field if it exists
        const manualInput = document.getElementById('manual-code');
        if (manualInput) {
            manualInput.value = certificateCode;
        }
        
        // Auto-submit the verification form
        const form = document.querySelector('form[action*="verify_code"]');
        if (form) {
            const codeInput = form.querySelector('input[name="code"]');
            if (codeInput) {
                codeInput.value = certificateCode;
                form.submit();
            }
        } else {
            // Redirect to verification page with code
            window.location.href = `/verify?code=${encodeURIComponent(certificateCode)}`;
        }
    }
    
    showStatus(message, type) {
        if (!this.statusDiv) return;
        
        const alertClass = `alert alert-${type}`;
        this.statusDiv.innerHTML = `
            <div class="${alertClass} alert-dismissible fade show" role="alert">
                ${message}
                <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
            </div>
        `;
        
        // Auto-hide info and success messages after 5 seconds
        if (type === 'info' || type === 'success') {
            setTimeout(() => {
                const alert = this.statusDiv.querySelector('.alert');
                if (alert) {
                    const bsAlert = new bootstrap.Alert(alert);
                    bsAlert.close();
                }
            }, 5000);
        }
    }
}

// Initialize scanner when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    // Only initialize if we're on a page with scanner elements
    if (document.getElementById('qr-video')) {
        new QRScanner();
    }
});

// Additional utility functions for QR scanning
const QRUtils = {
    // Generate QR code data URL for certificates
    generateQRData: function(certificateCode, verificationUrl) {
        return verificationUrl || `/verify?code=${certificateCode}`;
    },
    
    // Validate certificate code format
    isValidCertificateCode: function(code) {
        return /^[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$/.test(code);
    },
    
    // Format certificate code with dashes
    formatCertificateCode: function(code) {
        const clean = code.replace(/[^A-Z0-9]/g, '').toUpperCase();
        return clean.match(/.{1,4}/g)?.join('-') || clean;
    },
    
    // Check if device has camera capability
    hasCameraSupport: function() {
        return !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
    },
    
    // Request camera permissions
    requestCameraPermission: async function() {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ video: true });
            // Stop the stream immediately as we just wanted to check permissions
            stream.getTracks().forEach(track => track.stop());
            return true;
        } catch (error) {
            console.error('Camera permission denied:', error);
            return false;
        }
    }
};

// Export for use in other scripts
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { QRScanner, QRUtils };
}
