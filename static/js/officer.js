/* Government Officer Console */
(function () {
  let selectedId = null;

  async function loadQueue() {
    try {
      const data = await SevaSetu.api('/api/officer/dashboard');
      const c = data.counts;
      document.getElementById('off-kpis').innerHTML = `
        <div class="ss-kpi"><div class="ss-kpi-label">Assigned</div><div class="ss-kpi-value">${c.assigned}</div></div>
        <div class="ss-kpi"><div class="ss-kpi-label">Pending Review</div><div class="ss-kpi-value" style="color:var(--ss-amber);">${c.pending_review}</div></div>
        <div class="ss-kpi"><div class="ss-kpi-label">Info Requested</div><div class="ss-kpi-value" style="color:var(--ss-terracotta);">${c.info_requested}</div></div>
        <div class="ss-kpi"><div class="ss-kpi-label">Approved / Rejected</div><div class="ss-kpi-value" style="color:var(--ss-forest);">${c.approved} / ${c.rejected}</div></div>
      `;
      const listEl = document.getElementById('off-list');
      if (!data.applications.length) {
        listEl.innerHTML = '<div class="ss-small ss-muted">No applications assigned to you.</div>';
        return;
      }
      listEl.innerHTML = data.applications.map(a => `
        <div class="ss-card-muted ss-mb-2 ss-card-hover" style="padding:14px; cursor:pointer; ${selectedId === a.id ? 'border-color:var(--ss-forest); background:var(--ss-sage-soft);' : ''}" onclick="window.ssOffSelect(${a.id})">
          <div class="ss-between">
            <strong class="ss-mono">${SevaSetu.escapeHtml(a.reference_no)}</strong>
            ${SevaSetu.statusBadge(a.status)}
          </div>
          <div style="font-weight:600; margin-top:4px;">${SevaSetu.escapeHtml(a.applicant_name)} — ${SevaSetu.escapeHtml(a.service_name)}</div>
          <div class="ss-small ss-muted ss-mt-1">Readiness: ${a.readiness_score}% • Open Issues: ${a.latest_issue_count} • Banking: ${SevaSetu.escapeHtml(a.banking_status)}</div>
        </div>
      `).join('');
    } catch (e) {
      SevaSetu.toast(e.message, 'error');
    }
  }

  window.ssOffSelect = async function (id) {
    selectedId = id;
    const panel = document.getElementById('off-detail');
    panel.innerHTML = '<div class="ss-skeleton" style="height:240px;"></div>';
    try {
      const res = await SevaSetu.api(`/api/officer/applications/${id}`);
      const a = res.application;
      const formRows = Object.entries(a.form_data || {}).map(([k, v]) => `
        <tr><td class="ss-small" style="font-weight:600; width:38%;">${SevaSetu.escapeHtml(k.replace(/_/g, ' '))}</td><td class="ss-small">${SevaSetu.escapeHtml(v || '—')}</td></tr>
      `).join('');
      const docsHtml = (a.documents || []).map(d => `
        <div class="ss-between ss-small" style="padding:8px 0; border-bottom:1px solid var(--ss-border);">
          <div><strong>${SevaSetu.escapeHtml(d.original_filename)}</strong> (${SevaSetu.escapeHtml(d.doc_type)}) ${d.is_expired ? '<span class="ss-badge ss-badge-error">Expired</span>' : ''}</div>
          <a class="ss-btn ss-btn-outline ss-btn-sm" href="${d.preview_url}" target="_blank">Inspect File</a>
        </div>
      `).join('') || '<div class="ss-small ss-muted">No documents uploaded.</div>';
      const corrHtml = (a.corrections || []).map(c => `
        <div class="ss-small" style="padding:6px 0; border-bottom:1px solid var(--ss-border);">
          <strong>${SevaSetu.escapeHtml(c.field_name)}</strong> (${c.action}): <span class="ss-mono">${SevaSetu.escapeHtml(c.original_value || '')}</span> → <span class="ss-mono">${SevaSetu.escapeHtml(c.confirmed_value || '')}</span>
        </div>
      `).join('') || '<div class="ss-small ss-muted">No applicant corrections recorded.</div>';
      const issuesHtml = (a.latest_run?.issues || []).map(i => `
        <div class="ss-small" style="padding:7px 0; border-bottom:1px solid var(--ss-border);">
          ${SevaSetu.severityBadge(i.severity)} <strong>${SevaSetu.escapeHtml(i.field_name)}</strong>: ${SevaSetu.escapeHtml(i.explanation)}
        </div>
      `).join('') || '<div class="ss-small ss-muted">No open AI validation flags.</div>';

      panel.innerHTML = `
        <div class="ss-between ss-mb-2">
          <div>
            <span class="ss-mono" style="font-weight:700;">${SevaSetu.escapeHtml(a.reference_no)}</span>
            <h3 style="margin-top:2px;">${SevaSetu.escapeHtml(a.service_name)}</h3>
          </div>
          <div class="ss-flex">
            ${SevaSetu.statusBadge(a.status)}
            <a class="ss-btn ss-btn-outline ss-btn-sm" href="/api/applications/${a.id}/report.pdf">PDF Report</a>
          </div>
        </div>
        <div class="ss-alert ss-alert-sage ss-small">AI Readiness Score: <strong>${a.readiness_score}%</strong> (informational only — NOT approval or eligibility). Banking: <strong>${SevaSetu.escapeHtml(a.banking_status)}</strong>${a.banking?.is_simulated_mode ? ' (Simulated)' : ''}.</div>

        <h4 class="ss-mb-1">Submitted Application Data</h4>
        <div class="ss-table-wrap ss-mb-2"><table class="ss-table"><tbody>${formRows}</tbody></table></div>

        <h4 class="ss-mb-1">Uploaded Documents</h4>
        <div class="ss-mb-2">${docsHtml}</div>

        <h4 class="ss-mb-1">AI Validation Summary</h4>
        <div class="ss-mb-2">${issuesHtml}</div>

        <h4 class="ss-mb-1">Applicant-Confirmed Corrections</h4>
        <div class="ss-mb-3">${corrHtml}</div>

        <div class="ss-card-muted">
          <h4 class="ss-mb-2">Official Authority Decision</h4>
          <textarea class="ss-textarea ss-mb-2" id="off-remarks" rows="2" placeholder="Enter officer remarks (required for Info Requested or Reject)">${SevaSetu.escapeHtml(a.officer_remarks || '')}</textarea>
          <div class="ss-flex" style="flex-wrap:wrap;">
            <button type="button" class="ss-btn ss-btn-secondary ss-btn-sm" onclick="window.ssOffDecide(${a.id}, 'under_review')">Mark Under Review</button>
            <button type="button" class="ss-btn ss-btn-outline ss-btn-sm" onclick="window.ssOffDecide(${a.id}, 'info_requested')">Request Additional Info</button>
            <button type="button" class="ss-btn ss-btn-primary ss-btn-sm" onclick="window.ssOffDecide(${a.id}, 'approved')">Approve Application</button>
            <button type="button" class="ss-btn ss-btn-danger ss-btn-sm" onclick="window.ssOffDecide(${a.id}, 'rejected')">Reject Application</button>
          </div>
        </div>
      `;
      loadQueue();
    } catch (e) {
      panel.innerHTML = `<div class="ss-alert ss-alert-error">${SevaSetu.escapeHtml(e.message)}</div>`;
    }
  };

  window.ssOffDecide = async function (id, status) {
    const remarks = document.getElementById('off-remarks')?.value.trim() || '';
    try {
      await SevaSetu.api(`/api/officer/applications/${id}/decision`, {
        method: 'POST',
        body: { status, remarks },
      });
      SevaSetu.toast(`Application status updated to ${status.replace(/_/g, ' ')}.`, 'success');
      window.ssOffSelect(id);
    } catch (e) {
      SevaSetu.toast(e.message, 'error');
    }
  };

  loadQueue();
})();
