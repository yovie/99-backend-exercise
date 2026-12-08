const API_BASE = "http://localhost:6002/public-api";

const PAGE_SIZE = 10;

let usersPage = 1;
let listingsPage = 1;
let filterUserId = null;

async function callApi(path, options = {}) {
    const res = await fetch(API_BASE + path, options);
    let data = null;
    try {
        data = await res.json();
    } catch (e) {
        data = null;
    }
    return { status: res.status, data };
}

function setMsg(el, text, ok) {
    el.textContent = text;
    el.className = "msg " + (ok ? "ok" : "err");
}

function formatTimestamp(micros) {
    const d = new Date(micros / 1000);
    return d.toLocaleString();
}

function formatPrice(price) {
    return "$" + price.toLocaleString();
}

function escapeHtml(str) {
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function errorText(data, fallback) {
    if (!data || !data.errors) return fallback;
    return Array.isArray(data.errors) ? data.errors.join(", ") : data.errors;
}

// ---------- Users ----------

async function loadUsers() {
    const tbody = document.querySelector("#users-table tbody");
    const msg = document.getElementById("users-msg");

    const params = new URLSearchParams({
        page_num: usersPage,
        page_size: PAGE_SIZE,
    });

    const { status, data } = await callApi("/users?" + params.toString());

    if (status !== 200 || !data || data.result !== true) {
        setMsg(msg, errorText(data, "Failed to load users"), false);
        return;
    }

    const users = data.users || [];
    tbody.innerHTML = "";

    if (users.length === 0) {
        const row = document.createElement("tr");
        row.className = "empty-row";
        row.innerHTML = '<td colspan="3">No users found</td>';
        tbody.appendChild(row);
    }

    for (const user of users) {
        const row = document.createElement("tr");
        row.innerHTML = `
            <td>${user.id}</td>
            <td>${escapeHtml(user.name)}</td>
            <td>${formatTimestamp(user.created_at)}</td>
        `;
        tbody.appendChild(row);
    }

    document.getElementById("users-page-info").textContent = `Page ${usersPage}`;
    document.getElementById("users-prev-page").disabled = usersPage <= 1;
    document.getElementById("users-next-page").disabled = users.length < PAGE_SIZE;
    setMsg(msg, "", true);
}

// ---------- Listings ----------

async function loadListings() {
    const tbody = document.querySelector("#listings-table tbody");
    const msg = document.getElementById("listings-msg");

    const params = new URLSearchParams({
        page_num: listingsPage,
        page_size: PAGE_SIZE,
    });
    if (filterUserId !== null) {
        params.set("user_id", filterUserId);
    }

    const { status, data } = await callApi("/listings?" + params.toString());

    if (status !== 200 || !data || data.result !== true) {
        setMsg(msg, errorText(data, "Failed to load listings"), false);
        return;
    }

    const listings = data.listings || [];
    tbody.innerHTML = "";

    if (listings.length === 0) {
        const row = document.createElement("tr");
        row.className = "empty-row";
        row.innerHTML = '<td colspan="5">No listings found</td>';
        tbody.appendChild(row);
    }

    for (const listing of listings) {
        const row = document.createElement("tr");
        const user = listing.user;
        const userLabel = user
            ? `#${user.id} ${escapeHtml(user.name)}`
            : `#${listing.user_id} (unknown)`;

        row.innerHTML = `
            <td>${listing.id}</td>
            <td>${listing.listing_type}</td>
            <td>${formatPrice(listing.price)}</td>
            <td>${userLabel}</td>
            <td>${formatTimestamp(listing.created_at)}</td>
        `;
        tbody.appendChild(row);
    }

    document.getElementById("page-info").textContent = `Page ${listingsPage}`;
    document.getElementById("prev-page").disabled = listingsPage <= 1;
    document.getElementById("next-page").disabled = listings.length < PAGE_SIZE;
    setMsg(msg, "", true);
}

// ---------- Filter & pagination ----------

document.getElementById("filter-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const value = document.getElementById("filter-user-id").value;
    filterUserId = value === "" ? null : parseInt(value, 10);
    listingsPage = 1;
    loadListings();
});

document.getElementById("clear-filter").addEventListener("click", () => {
    document.getElementById("filter-user-id").value = "";
    filterUserId = null;
    listingsPage = 1;
    loadListings();
});

document.getElementById("prev-page").addEventListener("click", () => {
    if (listingsPage > 1) {
        listingsPage -= 1;
        loadListings();
    }
});

document.getElementById("next-page").addEventListener("click", () => {
    listingsPage += 1;
    loadListings();
});

document.getElementById("users-prev-page").addEventListener("click", () => {
    if (usersPage > 1) {
        usersPage -= 1;
        loadUsers();
    }
});

document.getElementById("users-next-page").addEventListener("click", () => {
    usersPage += 1;
    loadUsers();
});

// ---------- Init ----------
loadUsers();
loadListings();
