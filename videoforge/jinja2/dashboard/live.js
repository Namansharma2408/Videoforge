    async function refreshDashboard() {
      const current = document.getElementById('live-content');
      if (!document.hidden && !current.contains(document.activeElement)) {
        try {
          const url = new URL(window.location.href);
          url.searchParams.set('since', current.dataset.version);
          const response = await fetch(url);
          if (response.ok && response.status !== 204) {
            const page = new DOMParser().parseFromString(await response.text(), 'text/html');
            const updated = page.getElementById('live-content');
            if (updated && !current.contains(document.activeElement)) current.replaceWith(updated);
          }
        } catch {
          // A temporary disconnect will be picked up by the next poll.
        }
      }
      window.setTimeout(refreshDashboard, 2500);
    }
    window.setTimeout(refreshDashboard, 2500);
