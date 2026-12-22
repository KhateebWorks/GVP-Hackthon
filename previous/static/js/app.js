/* SevaSetu AI shared frontend utilities */
window.SevaSetu = (function () {
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.getAttribute('content') : '';

  function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  async function api(url, opts = {}) {
    const headers = Object.assign({ 'X-CSRF-Token': csrfToken }, opts.headers || {});
    const cfg = Object.assign({ credentials: 'same-origin' }, opts, { headers });
    if (opts.body && !(opts.body instanceof FormData) && typeof opts.body === 'object') {
      headers['Content-Type'] = 'application/json';
      cfg.body = JSON.stringify(opts.body);
    }
    const resp = await fetch(url, cfg);
    let data = {};
    try {
      data = await resp.json();
    } catch (_) {
      data = {};
    }
    if (!resp.ok) {
      const err = new Error(data.error || `Request failed (${resp.status})`);
      err.status = resp.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function toast(message, type = 'info') {
    let stack = document.getElementById('ss-toast-stack');
    if (!stack) {
      stack = document.createElement('div');
      stack.id = 'ss-toast-stack';
      stack.className = 'ss-toast-stack';
      document.body.appendChild(stack);
    }
    const el = document.createElement('div');
    el.className = `ss-toast ${type}`;
    el.textContent = message;
    stack.appendChild(el);
    setTimeout(() => {
      el.style.opacity = '0';
      el.style.transition = 'opacity 0.25s';
      setTimeout(() => el.remove(), 260);
    }, 3800);
  }

  function statusBadge(status) {
    const map = {
      draft: ['ss-badge-sage', 'Draft'],
      needs_correction: ['ss-badge-error', 'Needs Correction'],
      validated_ready: ['ss-badge-success', 'Ready to Submit'],
      submitted: ['ss-badge-info', 'Submitted'],
      under_review: ['ss-badge-warning', 'Under Review'],
      info_requested: ['ss-badge-terracotta', 'Info Requested'],
      approved: ['ss-badge-success', 'Approved'],
      rejected: ['ss-badge-critical', 'Rejected'],
      paid: ['ss-badge-success', 'Paid'],
      failed: ['ss-badge-error', 'Failed'],
      cancelled: ['ss-badge-sage', 'Cancelled'],
      pending: ['ss-badge-warning', 'Pending'],
    };
    const [cls, label] = map[status] || ['ss-badge-sage', String(status || 'unknown').replace(/_/g, ' ')];
    return `<span class="ss-badge ${cls}">${escapeHtml(label)}</span>`;
  }

  function severityBadge(sev) {
    const cls = {
      critical: 'ss-badge-critical',
      error: 'ss-badge-error',
      warning: 'ss-badge-warning',
      info: 'ss-badge-info',
    }[sev] || 'ss-badge-sage';
    return `<span class="ss-badge ${cls}">${escapeHtml(String(sev || '').toUpperCase())}</span>`;
  }

  function certaintyLabel(c) {
    const map = {
      confirmed_format_error: 'Confirmed Format Error',
      potential_inconsistency: 'Potential Inconsistency (Review)',
      uncertain_ai: 'Uncertain AI Signal',
    };
    return map[c] || c;
  }

  function formatDate(iso) {
    if (!iso) return '—';
    try {
      const d = new Date(iso);
      return d.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
    } catch (_) {
      return iso;
    }
  }

  // Dark mode initialization
  function initTheme() {
    const saved = localStorage.getItem('ss_theme') || 'light';
    document.documentElement.setAttribute('data-theme', saved);
    const btn = document.getElementById('ss-theme-toggle');
    if (btn) {
      btn.addEventListener('click', () => {
        const cur = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', cur);
        localStorage.setItem('ss_theme', cur);
      });
    }
  }

  // Language switcher (preserves current page & draft unsaved state via reload warning or auto-sync)
  function initLang() {
    const sel = document.getElementById('ss-lang-switch');
    if (!sel) return;
    sel.addEventListener('change', async () => {
      try {
        if (typeof window.ssSaveBeforeLanguageSwitch === 'function') {
          await window.ssSaveBeforeLanguageSwitch();
        }
        await api('/api/language', { method: 'POST', body: { lang: sel.value } });
        window.location.reload();
      } catch (e) {
        toast(e.message, 'error');
      }
    });
  }

  // Logout button
  function initLogout() {
    const btn = document.getElementById('ss-logout-btn');
    if (!btn) return;
    btn.addEventListener('click', async () => {
      try {
        const res = await api('/api/auth/logout', { method: 'POST' });
        window.location.href = res.redirect || '/';
      } catch (e) {
        window.location.href = '/logout';
      }
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    initTheme();
    initLang();
    initLogout();
  });

  return { api, toast, escapeHtml, statusBadge, severityBadge, certaintyLabel, formatDate, csrfToken };
})();
