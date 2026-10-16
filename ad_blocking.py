"""Page-level ad handling shared by regular tabs, split views, and the AI hub."""
from PyQt6.QtWebEngineCore import QWebEngineScript

YOUTUBE_AD_SCRIPT = r"""(() => {
    if (!/(^|\.)youtube\.com$/.test(location.hostname)) return;
    const style = document.createElement('style');
    style.textContent = `
        ytd-ad-slot-renderer, ytd-display-ad-renderer,
        ytd-promoted-sparkles-web-renderer, ytd-promoted-video-renderer,
        ytd-in-feed-ad-layout-renderer, ytd-banner-promo-renderer,
        #player-ads, #masthead-ad, .ytp-ad-overlay-container {
            display: none !important;
        }`;
    (document.head || document.documentElement).appendChild(style);
    function handleAd() {
        const player = document.querySelector('#movie_player');
        if (!player || !(player.classList.contains('ad-showing') ||
                         player.classList.contains('ad-interrupting'))) return;
        const skip = player.querySelector(
            '.ytp-ad-skip-button, .ytp-ad-skip-button-modern, .ytp-skip-ad-button');
        if (skip) skip.click();
        const video = player.querySelector('video');
        if (video && Number.isFinite(video.duration) && video.duration > 0) {
            try { video.currentTime = video.duration; } catch (_) {}
        }
    }
    // YouTube changes content without navigating, so keep watching the player.
    let queued = false;
    new MutationObserver(() => {
        if (queued) return;
        queued = true;
        setTimeout(() => { queued = false; handleAd(); }, 0);
    }).observe(document.documentElement, {subtree: true, childList: true,
                                         attributes: true, attributeFilter: ['class']});
    setInterval(handleAd, 500);
    handleAd();
})();
"""


def install_ad_scripts(profile):
    script = QWebEngineScript()
    script.setName('NoTrace YouTube ad handling')
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(False)
    script.setSourceCode(YOUTUBE_AD_SCRIPT)
    profile.scripts().insert(script)
