let stream = null;
let livenessVerified = false;
let detectionInterval = null;

function startLivenessDetection() {
    const modal = new bootstrap.Modal(document.getElementById('livenessModal'));
    modal.show();

    document.getElementById('livenessModal').addEventListener('shown.bs.modal', function() {
        initializeCamera();
        startAutoCapture();
    });

    document.getElementById('livenessModal').addEventListener('hidden.bs.modal', function() {
        stopCamera();
        stopAutoCapture();
    });
}

async function initializeCamera() {
    try {
        const video = document.getElementById('video');
        const cameraStatus = document.getElementById('cameraStatus');

        stream = await navigator.mediaDevices.getUserMedia({
            video: {
                width: 400,
                height: 300,
                facingMode: 'user'
            }
        });

        video.srcObject = stream;
        video.style.display = 'block';
        cameraStatus.style.display = 'none';

    } catch (err) {
        console.error('Error accessing camera:', err);
        document.getElementById('cameraStatus').innerHTML = `
            <i class="fas fa-exclamation-triangle fa-3x text-warning mb-3"></i>
            <p class="text-danger">Unable to access camera. Please check permissions.</p>
        `;
    }
}

function stopCamera() {
    if (stream) {
        stream.getTracks().forEach(track => track.stop());
        stream = null;
    }
}

async function sendFrameToServer(imageData) {
    try {
        const response = await fetch('http://localhost:8000/api/process-frame', {
            method: 'POST',
            body: imageData,
            headers: {
                'Content-Type': 'application/octet-stream'
            }
        });
        if (!response.ok) {
            throw new Error('Server error');
        }
        const result = await response.json();
        return result;
    } catch (error) {
        console.error('Error sending frame to server:', error);
        return null;
    }
}

function startAutoCapture() {
    const video = document.getElementById('video');
    const canvas = document.getElementById('canvas');
    const ctx = canvas.getContext('2d');

    detectionInterval = setInterval(async () => {
        if (!stream) return;

        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

        if (!livenessVerified) {
            // Convert canvas to blob
            canvas.toBlob(async (blob) => {
                if (!blob) return;
                const arrayBuffer = await blob.arrayBuffer();
                const uint8Array = new Uint8Array(arrayBuffer);

                const result = await sendFrameToServer(uint8Array);
                if (result && result.blink_detected && result.identity_verified) {
                    updateLivenessStatus(canvas.toDataURL('image/jpeg', 0.8));
                    stopAutoCapture();
                }
            }, 'image/jpeg', 0.8);
        }
    }, 3000);
}

function stopAutoCapture() {
    if (detectionInterval) {
        clearInterval(detectionInterval);
        detectionInterval = null;
    }
}

function captureImage() {
    const video = document.getElementById('video');
    const canvas = document.getElementById('canvas');
    const ctx = canvas.getContext('2d');

    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    const imageData = canvas.toDataURL('image/jpeg', 0.8);

    document.getElementById('livenessData').value = imageData;

    updateLivenessStatus(imageData);

    const modal = bootstrap.Modal.getInstance(document.getElementById('livenessModal'));
    modal.hide();

    stopAutoCapture();
}

function uploadLivenessImage() {
    document.getElementById('livenessImageInput').click();
}

function handleImageUpload(input) {
    const file = input.files[0];
    if (file) {
        const reader = new FileReader();
        reader.onload = function(e) {
            const imageData = e.target.result;
            document.getElementById('livenessData').value = imageData;
            updateLivenessStatus(imageData);
        };
        reader.readAsDataURL(file);
    }
}

function updateLivenessStatus(imageData) {
    const livenessStatus = document.getElementById('livenessStatus');
    const livenessResult = document.getElementById('livenessResult');
    const capturedImage = document.getElementById('capturedImage');
    const startBtn = document.getElementById('startLivenessBtn');
    const uploadBtn = document.getElementById('uploadImageBtn');

    livenessStatus.style.display = 'none';

    livenessResult.style.display = 'block';
    capturedImage.src = imageData;

    startBtn.style.display = 'none';
    uploadBtn.style.display = 'none';

    livenessVerified = true;
}

function resetLivenessDetection() {
    const livenessStatus = document.getElementById('livenessStatus');
    const livenessResult = document.getElementById('livenessResult');
    const startBtn = document.getElementById('startLivenessBtn');
    const uploadBtn = document.getElementById('uploadImageBtn');

    livenessStatus.style.display = 'block';
    livenessResult.style.display = 'none';
    startBtn.style.display = 'inline-block';
    uploadBtn.style.display = 'inline-block';

    document.getElementById('livenessData').value = '';
    document.getElementById('livenessImageInput').value = '';

    livenessVerified = false;
}
