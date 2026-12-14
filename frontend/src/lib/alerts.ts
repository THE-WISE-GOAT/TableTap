/**
 * Ready-pickup alerts for the takeaway customer.
 *
 * A phone in a pocket may be locked or the tab may be in the background, so the
 * alert uses three layers: the in-app banner (always), a short chime (after the
 * first tap unlocks audio), and a browser notification when the diner allowed
 * it. Nothing here throws into the page if a browser blocks one layer.
 */

type AudioWindow = Window & { webkitAudioContext?: typeof AudioContext };

let context: AudioContext | null = null;

/** Call from a user gesture; browsers block audio until then. */
export function unlockAlerts(): void {
  try {
    if (!context) {
      const Ctor = window.AudioContext ?? (window as AudioWindow).webkitAudioContext;
      if (!Ctor) return;
      context = new Ctor();
    }
    if (context.state === "suspended") void context.resume();
  } catch {
    // Audio is optional; the banner still shows.
  }
}

export function playReadyChime(): void {
  const ctx = context;
  if (!ctx || ctx.state !== "running") return;
  try {
    // Two rising notes: carries across a counter, not alarming.
    [880, 1174.66].forEach((frequency, index) => {
      const start = ctx.currentTime + index * 0.18;
      const oscillator = ctx.createOscillator();
      const gain = ctx.createGain();
      oscillator.type = "sine";
      oscillator.frequency.value = frequency;
      gain.gain.setValueAtTime(0.0001, start);
      gain.gain.exponentialRampToValueAtTime(0.28, start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.2);
      oscillator.connect(gain).connect(ctx.destination);
      oscillator.start(start);
      oscillator.stop(start + 0.22);
    });
  } catch {
    // Ignore a closed audio context.
  }
}

export async function requestNotificationPermission(): Promise<boolean> {
  if (typeof window === "undefined" || !("Notification" in window)) return false;
  if (Notification.permission === "granted") return true;
  if (Notification.permission === "denied") return false;
  try {
    return (await Notification.requestPermission()) === "granted";
  } catch {
    return false;
  }
}

export function showReadyNotification(
  title: string,
  body: string,
  tag: string,
): void {
  if (typeof window === "undefined" || !("Notification" in window)) return;
  if (Notification.permission !== "granted") return;

  const options: NotificationOptions = { body, tag };
  const fallback = () => {
    try {
      new Notification(title, options);
    } catch {
      // Some browsers only allow notifications through a service worker.
    }
  };

  const registration = navigator.serviceWorker;
  if (registration) {
    void registration.ready
      .then((ready) => ready.showNotification(title, options))
      .catch(fallback);
  } else {
    fallback();
  }
}
