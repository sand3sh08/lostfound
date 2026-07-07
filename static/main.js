/* ================================================================
   Lost & Found Management System — Global JavaScript
   ================================================================ */

document.addEventListener('DOMContentLoaded', () => {

  // ── AUTO-CLASSIFY FLASH MESSAGES ──────────────────────────────
  document.querySelectorAll('.flash[data-msg]').forEach(el => {
    const msg = (el.dataset.msg || el.textContent).toLowerCase();
    const isSuccess = msg.includes('success') || msg.includes('sent') ||
                      msg.includes('creat') || msg.includes('updat') ||
                      msg.includes('delet') || msg.includes('remov') ||
                      msg.includes('submit') || msg.includes('thank');
    el.classList.add(isSuccess ? 'success' : 'error');
    const icon = document.createElement('span');
    icon.className = 'flash-icon';
    icon.textContent = isSuccess ? '✓' : '!';
    el.prepend(icon);
    // Auto-dismiss after 5s
    setTimeout(() => {
      el.style.transition = 'opacity 0.5s';
      el.style.opacity = '0';
      setTimeout(() => el.remove(), 500);
    }, 5000);
  });

  // ── STAT NUMBER COUNTER ANIMATION ─────────────────────────────
  const observerOptions = { threshold: 0.3 };
  const counterObserver = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      const el = entry.target;
      if (el.dataset.counted) return;
      el.dataset.counted = '1';

      const target = parseInt(el.dataset.target || el.textContent) || 0;
      let current = 0;
      const duration = 900;
      const steps = 40;
      const increment = target / steps;
      const interval = duration / steps;

      const timer = setInterval(() => {
        current = Math.min(current + increment, target);
        el.textContent = Math.round(current);
        if (current >= target) clearInterval(timer);
      }, interval);
    });
  }, observerOptions);

  document.querySelectorAll('[data-counter]').forEach(el => {
    el.dataset.target = el.textContent;
    counterObserver.observe(el);
  });

  // ── RIPPLE EFFECT ON BUTTONS ───────────────────────────────────
  document.querySelectorAll('.btn').forEach(btn => {
    btn.addEventListener('click', function(e) {
      const rect = this.getBoundingClientRect();
      const ripple = document.createElement('span');
      const size = Math.max(rect.width, rect.height);
      ripple.style.cssText = `
        position:absolute;border-radius:50%;
        width:${size}px;height:${size}px;
        left:${e.clientX - rect.left - size/2}px;
        top:${e.clientY - rect.top - size/2}px;
        background:rgba(255,255,255,0.2);
        transform:scale(0);pointer-events:none;
        animation:rippleAnim 0.5s ease-out forwards;
      `;
      if (getComputedStyle(this).position === 'static') {
        this.style.position = 'relative';
      }
      this.style.overflow = 'hidden';
      this.appendChild(ripple);
      setTimeout(() => ripple.remove(), 500);
    });
  });

  // ── DELETE CONFIRMATION ────────────────────────────────────────
  document.querySelectorAll('[data-confirm]').forEach(el => {
    el.addEventListener('click', function(e) {
      const msg = this.dataset.confirm || 'Are you sure?';
      if (!confirm(msg)) e.preventDefault();
    });
  });



  // ── PASSWORD TOGGLE ────────────────────────────────────────────
  document.querySelectorAll('[data-toggle-pwd]').forEach(btn => {
    btn.addEventListener('click', () => {
      const target = document.getElementById(btn.dataset.togglePwd);
      if (!target) return;
      const isText = target.type === 'text';
      target.type = isText ? 'password' : 'text';
      btn.textContent = isText ? '👁' : '🙈';
    });
  });

  // ── FILE UPLOAD PREVIEW LABEL ──────────────────────────────────
  document.querySelectorAll('.file-input-wrap input[type="file"]').forEach(input => {
    input.addEventListener('change', function() {
      const label = this.closest('.file-input-wrap').querySelector('.file-label');
      if (label && this.files[0]) {
        label.textContent = this.files[0].name;
      }
    });
  });

  // ── PAGE TRANSITION ANIMATIONS ───────────────────────────────
  const mainView = document.querySelector('.page') || document.querySelector('.auth-page');
  if (mainView) {
    mainView.classList.add('page-enter');
  }

  // ── SMOOTH SCROLL REVEAL ANIMATIONS (LIKE EXAMPLE 1) ─────────
  const revealElements = document.querySelectorAll('.stat-card, .feature-card, .report-card, .step-card, .profile-card, .station-card, .hero, .view-container, .profile-header');
  
  // Apply base class natively to all target objects
  revealElements.forEach(el => {
    el.classList.add('animate-slide');
    el.style.animationPlayState = 'paused';
    el.style.opacity = '0'; // hide them initially before intersection
  });

  const cardObserver = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.style.opacity = '';
        entry.target.style.animationPlayState = 'running';
        cardObserver.unobserve(entry.target);
      }
    });
  }, { threshold: 0.1 });

  revealElements.forEach(card => cardObserver.observe(card));

});

// Ripple animation (injected once)
const style = document.createElement('style');
style.textContent = '@keyframes rippleAnim{to{transform:scale(2.5);opacity:0;}}';
document.head.appendChild(style);
