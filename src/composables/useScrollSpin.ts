import { onBeforeUnmount, onMounted, watch, type Ref } from "vue";
import { WheelGestures, type WheelEventState } from "wheel-gestures";

// A scroll gesture that starts at the top or bottom of the page and pushes past
// it spins the element, which then settles on the nearest half turn. Speeds are
// in degrees per 60fps frame.
const spinPerPixel = 0.25;
const maxSpinSpeed = 40;
const friction = 0.86;
const snapFrequency = 0.18;
const snapDelay = 20;
const glideReach = 0.5;
// Pixels from the top or bottom that still count as being at the edge
const edgeTolerance = 25;
// Wheel scrolling after a longer pause than this (ms) is a new gesture
const gesturePause = 300;
// How far a swipe has to slow down, and then speed up, to be a new one. The
// smallest increase in speed that counts is in pixels per millisecond.
const slowedTo = 0.6;
const spedUpBy = 1.5;
const minSpeedUp = 0.8;
// Evens out the speed of a swipe over about this long (ms)
const speedSmoothing = 60;
const frameMs = 1000 / 60;

// Finds where each swipe starts when they follow on from each other. Momentum
// only ever slows down, so scrolling that picks up again is a new swipe.
function createSwipeDetector() {
  let lastTime = -Infinity;
  let speed = 0;
  let fastest = 0;
  let slowest = Infinity;

  return function isNewSwipe(pixels: number, time: number) {
    const elapsed = time - lastTime;
    lastTime = time;
    const hasPaused = elapsed > gesturePause;
    if (hasPaused) {
      speed = 0;
    } else {
      const change = pixels / Math.max(elapsed, 1) - speed;
      speed += change * (1 - Math.exp(-elapsed / speedSmoothing));
    }

    fastest = Math.max(fastest, speed);
    if (speed < fastest * slowedTo) slowest = Math.min(slowest, speed);
    const hasSpedUp = speed > slowest * spedUpBy + minSpeedUp;
    if (!hasPaused && !hasSpedUp) return false;

    fastest = speed;
    slowest = Infinity;
    return true;
  };
}

export function useScrollSpin(
  target: Ref<HTMLElement | null>,
  enabled: () => boolean
) {
  let angle = 0;
  let velocity = 0;
  let snapTarget: number | undefined;
  let snapGlide = false;
  let lastInputTime = 0;
  let lastTouch: { x: number; y: number } | undefined;
  const isNewSwipe = createSwipeDetector();
  // The edges the current gesture started at; leaving them ends its spin
  let gestureEdges = { atTop: false, atBottom: false };
  // Where the page was at its last scroll event
  let lastScrollY = 0;
  let lastFrameTime: number | undefined;
  let frame: number | undefined;
  // Detects which wheel events are momentum. Fed from our own passive listener,
  // and told not to block page scrolling.
  const wheelGestures = WheelGestures({
    preventWheelAction: false,
    reverseSign: false,
  });

  function edges(scrollY = window.scrollY) {
    return {
      atTop: scrollY <= edgeTolerance,
      atBottom:
        scrollY + window.innerHeight >=
        document.documentElement.scrollHeight - edgeTolerance,
    };
  }

  function startGesture(scrollY?: number) {
    gestureEdges = edges(scrollY);
  }

  function trackGestureEdges() {
    const { atTop, atBottom } = edges();
    gestureEdges = {
      atTop: gestureEdges.atTop && atTop,
      atBottom: gestureEdges.atBottom && atBottom,
    };
  }

  function canSpin(pixels: number) {
    if (!enabled()) return false;

    return (
      (gestureEdges.atTop && pixels < 0) ||
      (gestureEdges.atBottom && pixels > 0)
    );
  }

  function addSpin(pixels: number) {
    if (!canSpin(pixels)) return;

    lastInputTime = performance.now();
    snapTarget = undefined;
    // Soft speed cap
    velocity =
      maxSpinSpeed *
      Math.tanh((velocity + pixels * spinPerPixel) / maxSpinSpeed);
    if (frame === undefined) {
      lastFrameTime = undefined;
      frame = window.requestAnimationFrame(step);
    }
  }

  function onWheel(event: WheelEvent) {
    // Pinching a trackpad to zoom sends wheel events with ctrlKey set
    if (event.ctrlKey) return;
    wheelGestures.feedWheel(event);
  }

  function onWheelGesture(state: WheelEventState) {
    if (state.isEnding) return;
    const [x, y] = state.axisDelta;
    if (Math.abs(x) > Math.abs(y)) return;

    // A busy page merges wheel events. The library caps them at 700px, which would
    // look like the swipe slowing down.
    const { deltaY, timeStamp } = state.event;
    const pixels = Math.max(Math.abs(y), Math.abs(deltaY));
    // The first one can also turn up after the swipe has already scrolled the
    // page, so go by where the page was before it
    if (isNewSwipe(pixels, timeStamp)) startGesture(lastScrollY);
    else trackGestureEdges();

    if (!state.isMomentum) addSpin(y);
  }

  function onScroll() {
    lastScrollY = window.scrollY;
  }

  function onTouchStart(event: TouchEvent) {
    // A second finger makes it a pinch, which never spins
    if (event.touches.length > 1) {
      gestureEdges = { atTop: false, atBottom: false };
      return;
    }
    const { clientX, clientY } = event.touches[0];
    lastTouch = { x: clientX, y: clientY };
    startGesture();
  }

  function onTouchMove(event: TouchEvent) {
    if (!lastTouch || event.touches.length > 1) return;
    trackGestureEdges();
    const { clientX, clientY } = event.touches[0];
    const x = lastTouch.x - clientX;
    const y = lastTouch.y - clientY;
    lastTouch = { x: clientX, y: clientY };
    if (Math.abs(y) >= Math.abs(x)) addSpin(y);
  }

  function onTouchEnd(event: TouchEvent) {
    if (event.touches.length > 0) return;
    lastTouch = undefined;
  }

  function step(now: number) {
    frame = undefined;
    const dt =
      lastFrameTime === undefined
        ? 1
        : Math.min((now - lastFrameTime) / frameMs, 3);
    lastFrameTime = now;

    if (now - lastInputTime < snapDelay) {
      velocity *= friction ** dt;
    } else {
      // Pick the target once so it can't flip mid-snap
      if (snapTarget === undefined) {
        const coast = (velocity * friction) / (1 - friction);
        snapTarget = Math.round((angle + coast) / 180) * 180;
        const distance = snapTarget - angle;
        snapGlide =
          Math.sign(distance) === Math.sign(velocity) &&
          Math.abs(coast) >= Math.abs(distance) * glideReach;
      }

      const distance = snapTarget - angle;
      if (Math.abs(distance) < 0.5 && Math.abs(velocity) < 0.5) {
        angle = snapTarget;
        velocity = 0;
      } else if (snapGlide) {
        // Decelerate at the rate that lands exactly on the target
        const glide =
          Math.abs(distance) / (Math.abs(distance) + Math.abs(velocity));
        velocity *= glide ** dt;
      } else {
        // Critically damped spring
        const acceleration =
          snapFrequency ** 2 * distance - 2 * snapFrequency * velocity;
        velocity += acceleration * dt;
      }
    }

    const stepSize = velocity * dt;
    // Never step past the target
    angle =
      snapTarget !== undefined &&
      Math.abs(stepSize) > Math.abs(snapTarget - angle) &&
      Math.sign(stepSize) === Math.sign(snapTarget - angle)
        ? snapTarget
        : angle + stepSize;
    if (target.value) target.value.style.rotate = `${angle}deg`;

    if (velocity !== 0 || angle !== snapTarget)
      frame = window.requestAnimationFrame(step);
  }

  function reset() {
    angle = 0;
    velocity = 0;
    snapTarget = undefined;
    if (frame !== undefined) window.cancelAnimationFrame(frame);
    frame = undefined;
  }

  // Bring the element back upright
  watch(enabled, (isEnabled) => {
    if (!isEnabled) reset();
  });

  onMounted(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    wheelGestures.on("wheel", onWheelGesture);
    window.addEventListener("wheel", onWheel, { passive: true });
    window.addEventListener("touchstart", onTouchStart, { passive: true });
    window.addEventListener("touchmove", onTouchMove, { passive: true });
    window.addEventListener("touchend", onTouchEnd, { passive: true });
    window.addEventListener("touchcancel", onTouchEnd, { passive: true });
  });

  onBeforeUnmount(() => {
    window.removeEventListener("scroll", onScroll);
    window.removeEventListener("wheel", onWheel);
    wheelGestures.off("wheel", onWheelGesture);
    window.removeEventListener("touchstart", onTouchStart);
    window.removeEventListener("touchmove", onTouchMove);
    window.removeEventListener("touchend", onTouchEnd);
    window.removeEventListener("touchcancel", onTouchEnd);
    reset();
  });
}
