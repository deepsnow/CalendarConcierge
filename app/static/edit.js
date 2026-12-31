// Opens the edit form that belongs to each Edit toggle.
document.querySelectorAll("details.edit[data-target]").forEach((toggle) => {
  const form = document.getElementById(toggle.dataset.target);
  if (!form) return;
  toggle.addEventListener("toggle", () => form.classList.toggle("open", toggle.open));
});
