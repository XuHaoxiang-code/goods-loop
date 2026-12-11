// 商品卡片「加入购物车」：原页面提交，不跳转，成功后就地提示并同步顶部角标
(function () {
    function cartLink() {
        return Array.from(document.querySelectorAll(".tb-links a"))
            .find(function (a) { return a.getAttribute("href") === "/cart"; });
    }

    function setCartBadge(count) {
        var link = cartLink();
        if (!link) return;
        link.textContent = count > 0 ? "购物车（" + count + "）" : "购物车";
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
            credentials: "same-origin",
            headers: { "X-Requested-With": "fetch" }
        })
            .then(function (resp) {
                if (!resp.ok) throw new Error("add failed");
                return resp.json();
            })
            .then(function (data) {
                // 服务端返回购物车去重后的真实件数：重复加入时角标保持不变
                setCartBadge(data.count);
                showToast(data.added ? "已加入购物车" : "该物品已加入购物车，请勿重复加入");
            })
            .catch(function () {
                showToast("加入失败，请重试");
            })
            .then(function () {
                if (button) button.disabled = false;
            });
    });
})();
