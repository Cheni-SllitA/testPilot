export async function downloadPageHTML() {
  return new Promise((resolve, reject) => {
    // Guard the extension-only APIs: without this, running the UI in a normal
    // browser tab fails with a bare "Cannot read properties of undefined".
    if (typeof chrome === "undefined" || !chrome.windows || !chrome.tabs) {
      return reject(
        new Error(
          "TestPilot must run as a Chrome extension to read the current page. " +
            "Load it from chrome://extensions and open it from the toolbar."
        )
      );
    }

    chrome.windows.getLastFocused({ populate: true }, (window) => {
      const tab = window.tabs?.find(t => t.active);

      if (!tab?.id) {
        return reject(new Error("No active tab found"));
      }

      console.log("[TestPilot] Targeting tab:", tab.url, "id:", tab.id);

      chrome.tabs.sendMessage(tab.id, { type: "GET_PAGE_HTML" }, (response) => {
        if (chrome.runtime.lastError) {
          return reject(new Error(chrome.runtime.lastError.message));
        }
        resolve(response);
      });
    });
  });
}