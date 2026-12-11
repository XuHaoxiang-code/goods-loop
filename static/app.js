// 商品卡片「加入购物车」：原页面提交，不跳转，成功后就地提示并更新角标
(function () {
    function cartLink() {
        return Array.from(document.querySelectorAll(".tb-links a"))
            .find(function (a) { return a.getAttribute("href") === "/cart"; });
    }

    function bumpCartBadge() {
        var link = cartLink();
        if (!link) return;
        var matched = link.textContent.match(/（(\d+)）/);
        var next = matched ? parseInt(matched[1], 10) + 1 : 1;
        link.textContent = "购物车（" + next + "）";
    }

    function showToast(message) {
        var toast = document.querySelector(".tb-toast");
        if (!toast) {
            toast = document.createElement("div");
            toast.className = "tb-toast";
            document.body.appendChild(toast);
        }
        toast.textContent = message;
        toast.classList.add("show");
        clearTimeout(toast._timer);
        toast._timer = setTimeout(function () {
            toast.classList.remove("show");
        }, 1800);
    }

    document.addEventListener("submit", function (event) {
        var form = event.target;
        if (!form || !form.classList.contains("js-add-cart")) return;
        event.preventDefault();

        var button = form.querySelector("button");
        if (button) button.disabled = true;

        fetch(form.action, {
            method: "POST",
            body: new FormData(form),
            credentials: "same-origin"
        })
            .then(function (resp) {
                if (!resp.ok) throw new Error("add failed");
                bumpCartBadge();
                showToast("已加入购物车");
            })
            .catch(function () {
                showToast("加入失败，请重试");
            })
            .then(function () {
                if (button) button.disabled = false;
            });
    });
})();
