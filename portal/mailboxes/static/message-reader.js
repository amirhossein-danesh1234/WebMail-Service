const frame = document.querySelector('.message-html');
let observer;

function fitMessage() {
  observer?.disconnect();
  const body = frame.contentDocument?.body;
  if (!body) return;

  function resize() {
    const height = Math.ceil(body.getBoundingClientRect().top + body.scrollHeight);
    // Keep an inner scrollbar for unusually long or oversized messages.
    const size = Math.min(height + 16, 2800);
    if (size > 16 && frame.style.height !== `${size}px`) {
      frame.style.height = `${size}px`;
    }
  }

  observer = new ResizeObserver(resize);
  observer.observe(body);
  resize();
}

if (frame) {
  frame.addEventListener('load', fitMessage);
  if (frame.contentDocument?.readyState === 'complete') fitMessage();
}
