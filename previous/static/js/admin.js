/* Admin Console JavaScript */
(function () {
  let overview = null;
  let svcChart = null;
  let catChart = null;

  document.querySelectorAll('[data-atab]').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('[data-atab]').forEach(b => b.classList.toggle('active', b === btn));
      ['overview', 'rules', 'services', 'monitor', 'users', 'audit'].forEach(t => {
        document.getElementById(`atab-${t}`)?.classList.toggle('ss-hidden', t !== btn.dataset.atab);
      });
    });
  });

  async function loadOverview() {
    try {
      overview = await SevaSetu.api('/api/admin/overview');
      const s = overview.summary;
      document.getElementById('adm-kpis').innerHTML = `
        <div class="ss-kpi"><div class="ss-kpi-label">Total Applications</div><div class="ss-kpi-value">${s.total_applications}</div><div class="ss-kpi-sub">${s.total_validation_runs} validation runs</div></div>
        <div class="ss-kpi"><div class="ss-kpi-label">Needs Correction / Review</div><div class="ss-kpi-value" style="color:var(--ss-terracotta);">${s.needs_correction} / ${s.under_review}</div><div class="ss-kpi-sub">${s.with_validation_errors} with active flags</div></div>
        <div class="ss-kpi"><div class="ss-kpi-label">Banking Records</div><div class="ss-kpi-value">${s.banking_records}</div><div class="ss-kpi-sub">${s.banking_simulated_count} simulated • ${s.banking_verified_provider} provider</div></div>
        <div class="ss-kpi"><div class="ss-kpi-label">Payments Paid (Demo)</div><div class="ss-kpi-value">₹${s.payments_paid_inr.toFixed(0)}</div><div class="ss-kpi-sub">${s.payments_total} transaction(s)</div></div>
      `;

      renderCharts();
      renderFlagged();
      renderRules();
      renderServices();
      renderMonitor();
      renderUsers();
      renderAudit();
    } catch (e) {
      SevaSetu.toast(e.message, 'error');
    }
  }

  function renderCharts() {
    if (typeof Chart === 'undefined') return;
    const svcCtx = document.getElementById('chart-services');
    if (svcCtx) {
      if (svcChart) svcChart.destroy();
      svcChart = new Chart(svcCtx, {
        type: 'bar',
        data: {
          labels: overview.service_breakdown.map(x => x.service_name),
          datasets: [{
            label: 'Applications',
            data: overview.service_breakdown.map(x => x.count),
            backgroundColor: '#354B43',
            borderRadius: 6,
          }],
        },
        options: { responsive: true, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } },
      });
    }
    const catCtx = document.getElementById('chart-categories');
    if (catCtx) {
      if (catChart) catChart.destroy();
      const cats = Object.keys(overview.error_categories);
      catChart = new Chart(catCtx, {
        type: 'doughnut',
        data: {
          labels: cats.length ? cats : ['No Issues'],
          datasets: [{
            data: cats.length ? Object.values(overview.error_categories) : [1],
            backgroundColor: ['#C76B50', '#D9A441', '#354B43', '#6B9483', '#2D5D6B', '#8C1D18'],
          }],
        },
        options: { responsive: true },
      });
    }
  }

  function renderFlagged() {
    const el = document.getElementById('adm-flagged');
    if (!overview.flagged_applications.length) {
      el.innerHTML = '<div class="ss-small ss-muted">No applications currently have open validation flags.</div>';
      return;
    }
    el.innerHTML = `<div class="ss-table-wrap"><table class="ss-table">
      <thead><tr><th>Ref</th><th>Applicant</th><th>Service</th><th>Status</th><th>Readiness</th><th>Open Issues</th><th>Action</th></tr></thead>
      <tbody>${overview.flagged_applications.map(a => `
        <tr>
          <td class="ss-mono">${SevaSetu.escapeHtml(a.reference_no)}</td>
          <td>${SevaSetu.escapeHtml(a.applicant_name)}</td>
          <td>${SevaSetu.escapeHtml(a.service_name)}</td>
          <td>${SevaSetu.statusBadge(a.status)}</td>
          <td>${a.readiness_score}%</td>
          <td><strong>${a.latest_issue_count}</strong></td>
          <td><a class="ss-btn ss-btn-outline ss-btn-sm" href="/applications/${a.id}">Inspect</a></td>
        </tr>`).join('')}</tbody>
    </table></div>`;
  }

  function renderRules() {
    const sel = document.getElementById('sim-service');
    sel.innerHTML = overview.services.map(s => `<option value="${s.id}">${SevaSetu.escapeHtml(s.name_en)}</option>`).join('');
    document.getElementById('adm-rules-list').innerHTML = overview.rules.map(r => `
      <div class="ss-card-muted ss-mb-2" style="padding:12px 14px;">
        <div class="ss-between">
          <div><strong class="ss-mono">${SevaSetu.escapeHtml(r.rule_code)}</strong> ${SevaSetu.severityBadge(r.severity)} <span class="ss-badge ss-badge-sage">${SevaSetu.escapeHtml(r.field_name)}</span></div>
          <button type="button" class="ss-btn ss-btn-sm ${r.is_active ? 'ss-btn-outline' : 'ss-btn-primary'}" onclick="window.ssToggleRule(${r.id}, ${!r.is_active})">${r.is_active ? 'Disable' : 'Enable'}</button>
        </div>
        <div class="ss-small ss-muted ss-mt-1">${SevaSetu.escapeHtml(r.message_en)}</div>
      </div>
    `).join('');
  }

  window.ssToggleRule = async function (id, active) {
    try {
      await SevaSetu.api(`/api/admin/rules/${id}`, { method: 'PUT', body: { is_active: active } });
      SevaSetu.toast(`Rule ${active ? 'enabled' : 'disabled'}.`, 'success');
      loadOverview();
    } catch (e) { SevaSetu.toast(e.message, 'error'); }
  };

  function getSimPayload() {
    let params = {}, sample = {};
    try { params = JSON.parse(document.getElementById('sim-params').value); } catch (_) { throw new Error('Invalid Params JSON'); }
    try { sample = JSON.parse(document.getElementById('sim-sample').value); } catch (_) { throw new Error('Invalid Sample Application JSON'); }
    return {
      service_id: Number(document.getElementById('sim-service').value),
      sample_form: sample,
      candidate_rule: {
        rule_code: document.getElementById('sim-code').value.trim(),
        field_name: document.getElementById('sim-field').value.trim(),
        rule_type: document.getElementById('sim-type').value,
        severity: document.getElementById('sim-sev').value,
        category: 'format',
        params,
        message_en: document.getElementById('sim-msg').value.trim(),
      },
    };
  }

  document.getElementById('btn-run-sim')?.addEventListener('click', async () => {
    try {
      const res = await SevaSetu.api('/api/admin/rules/simulate', { method: 'POST', body: getSimPayload() });
      document.getElementById('sim-output').innerHTML = `
        <div class="ss-alert ${res.candidate_rule_triggered ? 'ss-alert-warning' : 'ss-alert-success'} ss-small">
          <strong>Dry-Run Complete:</strong> Candidate rule triggered = <strong>${res.candidate_rule_triggered}</strong> (${res.total_issues} total issue(s) on sample).
          <div>${SevaSetu.escapeHtml(res.note)}</div>
        </div>
      `;
    } catch (e) { SevaSetu.toast(e.message, 'error'); }
  });

  document.getElementById('btn-save-rule')?.addEventListener('click', async () => {
    try {
      const p = getSimPayload();
      await SevaSetu.api('/api/admin/rules', {
        method: 'POST',
        body: Object.assign({ service_id: p.service_id, is_active: true }, p.candidate_rule),
      });
      SevaSetu.toast('Rule saved and activated!', 'success');
      loadOverview();
    } catch (e) { SevaSetu.toast(e.message, 'error'); }
  });

  function renderServices() {
    document.getElementById('adm-services-list').innerHTML = `<div class="ss-table-wrap"><table class="ss-table">
      <thead><tr><th>Service</th><th>Dept</th><th>Banking</th><th>Fee (INR)</th><th>Required Docs</th></tr></thead>
      <tbody>${overview.services.map(s => `
        <tr>
          <td><strong>${SevaSetu.escapeHtml(s.name_en)}</strong><div class="ss-small ss-mono ss-muted">${s.code}</div></td>
          <td class="ss-small">${SevaSetu.escapeHtml(s.department_name || '')}</td>
          <td>${s.requires_banking ? '<span class="ss-badge ss-badge-info">Required</span>' : 'No'}</td>
          <td>${s.has_application_fee ? `₹${s.fee_amount_inr}` : 'Free'}</td>
          <td class="ss-small">${s.required_docs.length} docs</td>
        </tr>`).join('')}</tbody>
    </table></div>`;
  }

  function renderMonitor() {
    document.getElementById('adm-banking').innerHTML = overview.banking_records.length
      ? `<div class="ss-table-wrap"><table class="ss-table">
          <thead><tr><th>App ID</th><th>Holder</th><th>Masked Account</th><th>IFSC</th><th>Status</th><th>Mode</th></tr></thead>
          <tbody>${overview.banking_records.map(b => `
            <tr><td>#${b.application_id}</td><td>${SevaSetu.escapeHtml(b.account_holder_name)}</td><td class="ss-mono">${SevaSetu.escapeHtml(b.account_number_masked)}</td><td class="ss-mono">${SevaSetu.escapeHtml(b.ifsc_code)}</td><td>${SevaSetu.escapeHtml(b.verification_status)}</td><td>${b.is_simulated_mode ? '<span class="ss-badge ss-badge-warning">Simulated</span>' : '<span class="ss-badge ss-badge-success">Sandbox</span>'}</td></tr>`).join('')}</tbody>
        </table></div>`
      : '<div class="ss-small ss-muted">No banking records yet.</div>';

    document.getElementById('adm-payments').innerHTML = overview.payments.length
      ? `<div class="ss-table-wrap"><table class="ss-table">
          <thead><tr><th>Receipt</th><th>App Ref</th><th>Amount</th><th>Status</th><th>Mode</th></tr></thead>
          <tbody>${overview.payments.map(p => `
            <tr><td class="ss-mono">${SevaSetu.escapeHtml(p.receipt_no)}</td><td class="ss-mono">${SevaSetu.escapeHtml(p.application_ref)}</td><td>₹${p.amount_inr.toFixed(2)}</td><td>${SevaSetu.statusBadge(p.status)}</td><td>${p.is_simulated ? 'Simulated' : 'Razorpay Test'}</td></tr>`).join('')}</tbody>
        </table></div>`
      : '<div class="ss-small ss-muted">No payment transactions recorded yet.</div>';
  }

  function renderUsers() {
    document.getElementById('off-dept').innerHTML = overview.departments.map(d => `<option value="${d.id}">${SevaSetu.escapeHtml(d.name)}</option>`).join('');
    document.getElementById('adm-users').innerHTML = `<div class="ss-table-wrap"><table class="ss-table">
      <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Department</th></tr></thead>
      <tbody>${overview.users.map(u => `
        <tr><td>${SevaSetu.escapeHtml(u.full_name)}</td><td class="ss-small">${SevaSetu.escapeHtml(u.email)}</td><td><span class="ss-badge ss-badge-sage">${SevaSetu.escapeHtml(u.role)}</span></td><td class="ss-small">${SevaSetu.escapeHtml(u.department_name || '—')}</td></tr>`).join('')}</tbody>
    </table></div>`;
  }

  document.getElementById('adm-add-officer')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      await SevaSetu.api('/api/admin/officers', {
        method: 'POST',
        body: {
          full_name: document.getElementById('off-name').value.trim(),
          email: document.getElementById('off-email').value.trim(),
          department_id: Number(document.getElementById('off-dept').value),
          password: document.getElementById('off-pw').value,
        },
      });
      SevaSetu.toast('Officer created!', 'success');
      e.target.reset();
      loadOverview();
    } catch (err) { SevaSetu.toast(err.message, 'error'); }
  });

  function renderAudit() {
    document.getElementById('adm-audit').innerHTML = `<div class="ss-table-wrap"><table class="ss-table">
      <thead><tr><th>Timestamp</th><th>Action</th><th>Role</th><th>App Ref</th><th>Original → New (Redacted)</th></tr></thead>
      <tbody>${overview.audit_logs.map(a => `
        <tr>
          <td class="ss-small">${SevaSetu.formatDate(a.timestamp)}</td>
          <td class="ss-mono">${SevaSetu.escapeHtml(a.action)}</td>
          <td><span class="ss-badge ss-badge-sage">${SevaSetu.escapeHtml(a.user_role)}</span></td>
          <td class="ss-mono">${SevaSetu.escapeHtml(a.application_ref || '—')}</td>
          <td class="ss-small ss-mono">${SevaSetu.escapeHtml((a.original_value_redacted || '').slice(0, 60))} → ${SevaSetu.escapeHtml((a.new_value_redacted || '').slice(0, 60))}</td>
        </tr>`).join('')}</tbody>
    </table></div>`;
  }

  loadOverview();
})();
