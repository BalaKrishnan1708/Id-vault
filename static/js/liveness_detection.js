/**
 * Simple liveness detection using webcam and blink detection.
 * This example uses the face-api.js library for face and eye detection.
 * 
 * Note: face-api.js must be included in the HTML for this to work.
 */

async function setupLivenessDetection(videoElement, statusElement, hiddenInput) {
  await faceapi.nets.tinyFaceDetector.loadFromUri('/models');
  await faceapi.nets.faceLandmark68Net.loadFromUri('/models');

  const constraints = {
    video: true,
    audio: false
  };

  let blinkCount = 0;
  let lastBlinkTime = 0;
  const requiredBlinks = 2;

  // Start video stream
  navigator.mediaDevices.getUserMedia(constraints)
    .then((stream) => {
      videoElement.srcObject = stream;
    })
    .catch((err) => {
      console.error("Error accessing webcam: ", err);
      statusElement.textContent = "Webcam access denied or not available.";
    });

  videoElement.addEventListener('play', () => {
    const canvas = faceapi.createCanvasFromMedia(videoElement);
    videoElement.parentNode.appendChild(canvas);
    const displaySize = { width: videoElement.width, height: videoElement.height };
    faceapi.matchDimensions(canvas, displaySize);

    setInterval(async () => {
      const detections = await faceapi.detectSingleFace(videoElement, new faceapi.TinyFaceDetectorOptions()).withFaceLandmarks();
      canvas.getContext('2d').clearRect(0, 0, canvas.width, canvas.height);

      if (detections) {
        const resizedDetections = faceapi.resizeResults(detections, displaySize);
        faceapi.draw.drawFaceLandmarks(canvas, resizedDetections);

        // Simple blink detection logic based on eye aspect ratio
        const leftEye = resizedDetections.landmarks.getLeftEye();
        const rightEye = resizedDetections.landmarks.getRightEye();

        function eyeAspectRatio(eye) {
          const p2p6 = Math.hypot(eye[1].x - eye[5].x, eye[1].y - eye[5].y);
          const p3p5 = Math.hypot(eye[2].x - eye[4].x, eye[2].y - eye[4].y);
          const p1p4 = Math.hypot(eye[0].x - eye[3].x, eye[0].y - eye[3].y);
          return (p2p6 + p3p5) / (2.0 * p1p4);
        }

        const leftEAR = eyeAspectRatio(leftEye);
        const rightEAR = eyeAspectRatio(rightEye);
        const ear = (leftEAR + rightEAR) / 2.0;

        const blinkThreshold = 0.25;
        const now = Date.now();

        if (ear < blinkThreshold && now - lastBlinkTime > 1000) {
          blinkCount++;
          lastBlinkTime = now;
          statusElement.textContent = `Blink detected (${blinkCount}/${requiredBlinks})`;
        }

        if (blinkCount >= requiredBlinks) {
          statusElement.textContent = "Liveness verified!";
          hiddenInput.value = "true";
          // Stop video stream
          videoElement.srcObject.getTracks().forEach(track => track.stop());
        }
      } else {
        statusElement.textContent = "No face detected. Please position your face in front of the camera.";
      }
    }, 500);
  });
}
