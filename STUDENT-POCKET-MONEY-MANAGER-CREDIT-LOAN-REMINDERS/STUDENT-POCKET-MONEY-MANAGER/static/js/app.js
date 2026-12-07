document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".close-alert").forEach(button => {
    button.addEventListener("click", () => button.parentElement.remove());
  });
  document.querySelectorAll(".toggle-password").forEach(button => {
    button.addEventListener("click", () => {
      const input = document.getElementById(button.dataset.target);
      if (!input) return;
      input.type = input.type === "password" ? "text" : "password";
      button.textContent = input.type === "password" ? "Show" : "Hide";
    });
  });
  document.querySelectorAll(".alert").forEach(alert => {
    setTimeout(() => alert.remove(), 5000);
  });
});