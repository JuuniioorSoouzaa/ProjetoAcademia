const video = document.getElementById('hero-video');
const playback = document.getElementById('hero-playback');
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
let pausedByVisitor = false;

function updateButton() {
  playback.textContent = video.paused ? 'Reproduzir vídeo' : 'Pausar vídeo';
}

function playVideo() {
  if (!video.hasAttribute('src')) video.src = video.dataset.src;
  video.play().catch(updateButton);
}

function syncMotionPreference() {
  if (reducedMotion.matches) {
    video.pause();
  } else if (!pausedByVisitor) {
    playVideo();
  }
}

if (video.canPlayType('video/mp4')) {
  playback.hidden = false;
  playback.addEventListener('click', () => {
    pausedByVisitor = !video.paused;
    if (pausedByVisitor) {
      video.pause();
    } else {
      playVideo();
    }
  });
  video.addEventListener('play', updateButton);
  video.addEventListener('pause', updateButton);
  video.addEventListener('error', () => {
    video.removeAttribute('src');
    video.load();
    playback.hidden = true;
  });
  reducedMotion.addEventListener('change', syncMotionPreference);
  syncMotionPreference();
}
