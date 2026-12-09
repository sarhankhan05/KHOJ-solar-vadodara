// Runs only inside the Capacitor app. In a normal browser this does nothing.
export async function startNative() {
  if (!window.Capacitor?.isNativePlatform?.()) return;
  try {
    const { StatusBar, Style } = await import('@capacitor/status-bar');
    await StatusBar.setStyle({ style: Style.Dark });
  } catch { /* status bar is cosmetic */ }
  try {
    // The app draws its own animated opening, so hide the plain native splash right away.
    const { SplashScreen } = await import('@capacitor/splash-screen');
    await SplashScreen.hide();
  } catch { /* ignore */ }
}
