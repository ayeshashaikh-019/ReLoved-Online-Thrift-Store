document.querySelectorAll(".flash").forEach((item) => {
    window.setTimeout(() => {
        item.classList.add("flash-hide");
        window.setTimeout(() => item.remove(), 450);
    }, 4200);
});
document.querySelectorAll("form").forEach((form) => {
    form.addEventListener("submit", () => {
        const button = form.querySelector("button[type='submit'], button:not([type])");
        if (button && !button.disabled) {
            button.dataset.originalText = button.textContent;
            button.classList.add("is-loading");
        }
    });
});
