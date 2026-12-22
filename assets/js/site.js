// Shop button in the menu: shows the "under construction" message
(function () {
	var notice = document.getElementById('shop-notice');

	document.querySelector('[data-open-shop]').addEventListener('click', function () {
		notice.showModal();
	});

	// A press on the dimmed page around the message closes it too
	notice.addEventListener('click', function (event) {
		if (event.target !== notice) return;
		var box = notice.getBoundingClientRect();
		var inside = event.clientX >= box.left && event.clientX <= box.right &&
			event.clientY >= box.top && event.clientY <= box.bottom;
		if (!inside) notice.close();
	});
})();
