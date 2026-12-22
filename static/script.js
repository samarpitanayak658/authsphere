document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-password-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const input = button.closest(".password-wrap").querySelector("input");
      const visible = input.type === "password";
      input.type = visible ? "text" : "password";
      button.textContent = visible ? "Hide" : "Show";
      button.setAttribute("aria-label", `${visible ? "Hide" : "Show"} password`);
    });
  });
  document.querySelectorAll("form[data-validate]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const password = form.querySelector('[name="password"]');
      const confirm = form.querySelector('[name="confirm_password"]');
      if (password && password.value.length < 8) {
        event.preventDefault(); password.setCustomValidity("Use at least 8 characters."); password.reportValidity(); password.setCustomValidity("");
      } else if (confirm && password.value !== confirm.value) {
        event.preventDefault(); confirm.setCustomValidity("Your passwords don’t match."); confirm.reportValidity(); confirm.setCustomValidity("");
      }
    });
  });
  const forgot = document.querySelector("[data-forgot]");
  forgot?.addEventListener("click", (event) => {
    event.preventDefault();
    let notice = document.querySelector(".forgot-note");
    if (!notice) { notice = document.createElement("p"); notice.className = "forgot-note"; notice.textContent = "Password reset isn’t enabled yet. Please contact your administrator."; forgot.closest(".label-row").after(notice); }
  });
});
