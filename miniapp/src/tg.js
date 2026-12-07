export const tg = window.Telegram?.WebApp;

export function confirm(text) {
  return new Promise((resolve) => {
    if (tg?.showConfirm) tg.showConfirm(text, (ok) => resolve(ok));
    else resolve(true);
  });
}

export function notify(text) {
  if (tg?.showAlert) tg.showAlert(text);
}

export function haptic(type = "success") {
  tg?.HapticFeedback?.notificationOccurred?.(type);
}

export function useBackButton(onBack) {
  // Called from effects: show Telegram's native back button while a sub-screen is open.
  if (!tg?.BackButton) return () => {};
  tg.BackButton.onClick(onBack);
  tg.BackButton.show();
  return () => {
    tg.BackButton.offClick(onBack);
    tg.BackButton.hide();
  };
}
