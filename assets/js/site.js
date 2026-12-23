// Shop button in the menu: shows the "under construction" message
(function () {
	var notice = document.getElementById('shop-notice');
	document.querySelector('[data-open-shop]').addEventListener('click', function () {
		notice.showModal();
	});
	// The message fills the pop-up, so a press on the pop-up itself is outside it
	notice.addEventListener('click', function (event) {
		if (event.target === notice) notice.close();
	});
})();

// Gallery: moves on its own in an endless loop. Hold it to stop it, drag or
// swipe to move it, press a photo to zoom in. Without this file it is still a
// normal sideways-scrolling strip.
(function () {
	var track = document.querySelector('.gallery-track');
	if (!track) return;

	var SPEED = 0.035;        // pixels per millisecond
	var HOLD = 350;           // a press longer than this is a hold, not a tap
	var DRAG = 6;             // pixels of movement before a press becomes a drag
	var REST = 900;           // wait after a swipe or wheel before moving again

	var controls = document.querySelector('.gallery-controls');
	var toggle = controls.querySelector('[data-gallery="toggle"]');
	var zoom = document.querySelector('.zoom');
	var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

	/* Endless loop: a copy of the tiles before the real ones, and as many after
	   as it takes to fill the screen (more when there are only a few photos) */

	var originals = Array.prototype.slice.call(track.children);

	function copyTiles() {
		var copies = document.createDocumentFragment();
		originals.forEach(function (tile) {
			var copy = tile.cloneNode(true);
			copy.setAttribute('aria-hidden', 'true');
			copy.querySelector('button').tabIndex = -1;
			copies.appendChild(copy);
		});
		return copies;
	}

	track.insertBefore(copyTiles(), originals[0]);
	track.classList.add('is-looping');
	controls.hidden = false;

	var loop = 0;             // width of one set of tiles
	var position = 0;
	var written = 0;          // last scrollLeft set here, to notice other scrolling

	function moveBy(distance) {
		position += distance;
		if (position >= loop * 2) position -= loop;
		if (position < loop) position += loop;
		track.scrollLeft = position;
		written = track.scrollLeft;
	}

	function measure() {
		var progress = loop ? position / loop : 1;
		loop = originals[0].offsetLeft - track.children[0].offsetLeft;
		var sets = track.children.length / originals.length;
		for (; loop > 0 && (sets - 2) * loop < track.clientWidth; sets++) {
			track.appendChild(copyTiles());
		}
		position = progress * loop;
		moveBy(0);
	}

	/* Movement */

	var paused = reduceMotion.matches;
	var onScreen = true;
	var touching = false;
	var press = null;         // the mouse press in progress
	var velocity = SPEED;
	var glide = 0;            // distance left to travel after an arrow button
	var restUntil = 0;
	var lastFrame = performance.now();

	function tileFocused() { return track.querySelector(':focus-visible'); }

	function frame(now) {
		var elapsed = Math.min(now - lastFrame, 100);
		lastFrame = now;

		if (!press && Math.abs(track.scrollLeft - written) > 2) {
			// Swipe, wheel or keyboard focus scrolled it: follow, then rest
			position = written = track.scrollLeft;
			velocity = 0;
			glide = 0;
			restUntil = now + REST;
		}

		if (!press && !touching && now >= restUntil) {
			var step;
			if (glide) {
				step = Math.abs(glide) < 1 ? glide : glide * (1 - Math.exp(-elapsed / 160));
				glide -= step;
				velocity = 0;
			} else {
				var target = paused || !onScreen || zoom.open || tileFocused() ? 0 : SPEED;
				velocity = target + (velocity - target) * Math.exp(-elapsed / 300);
				step = Math.abs(velocity) < 0.002 ? 0 : velocity * elapsed;
			}
			// A swipe can end on the copies, even when paused: go back to the real tiles
			var onCopies = position < loop || position >= loop * 2;
			if (step || (onCopies && !tileFocused())) moveBy(step);
		}
		requestAnimationFrame(frame);
	}

	function setPaused(value) {
		paused = value;
		toggle.classList.toggle('is-paused', paused);
		toggle.setAttribute('aria-label', paused ? 'Play gallery' : 'Pause gallery');
	}

	toggle.addEventListener('click', function () { setPaused(!paused); });
	controls.querySelector('[data-gallery="prev"]').addEventListener('click', function () {
		glide = -track.clientWidth * 0.6;
	});
	controls.querySelector('[data-gallery="next"]').addEventListener('click', function () {
		glide = track.clientWidth * 0.6;
	});

	/* Hold and drag. Touch swipes are native scrolling; the mouse is done here. */

	var pressedAt = 0;
	var dragged = false;

	track.addEventListener('pointerdown', function (event) {
		pressedAt = performance.now();
		dragged = false;
		if (event.pointerType !== 'mouse' || event.button !== 0) return;
		press = { startX: event.clientX, x: event.clientX, time: pressedAt };
		velocity = 0;
		glide = 0;
	});

	window.addEventListener('pointermove', function (event) {
		if (!press || event.pointerType !== 'mouse') return;
		if (!dragged && Math.abs(event.clientX - press.startX) < DRAG) return;
		dragged = true;
		track.classList.add('is-dragging');

		var now = performance.now();
		var distance = press.x - event.clientX;
		velocity = Math.max(-3, Math.min(3, distance / Math.max(now - press.time, 8)));
		press.x = event.clientX;
		press.time = now;
		moveBy(distance);
	});

	function release() {
		if (!press) return;
		if (performance.now() - press.time > 80) velocity = 0;
		press = null;
		track.classList.remove('is-dragging');
	}

	window.addEventListener('pointerup', release);
	window.addEventListener('pointercancel', release);
	window.addEventListener('blur', release);
	track.addEventListener('dragstart', function (event) { event.preventDefault(); });

	track.addEventListener('touchstart', function () {
		touching = true;
		velocity = 0;
		glide = 0;
	}, { passive: true });

	function touchDone(event) { touching = event.touches.length > 0; }
	track.addEventListener('touchend', touchDone);
	track.addEventListener('touchcancel', touchDone);

	// Holding a photo on a phone should stop the gallery, not open the image menu
	track.addEventListener('contextmenu', function (event) {
		if (touching) event.preventDefault();
	});

	// Tabbing to a photo that is only partly showing brings all of it into view
	track.addEventListener('focusin', function (event) {
		if (tileFocused()) event.target.scrollIntoView({ block: 'nearest', inline: 'nearest' });
	});

	/* Zoom view */

	var zoomImage = zoom.querySelector('img');
	var zoomText = zoom.querySelector('p');
	var current = 0;
	var blurOnClose = null;

	function show(index) {
		current = (index + originals.length) % originals.length;
		var source = originals[current].querySelector('img');
		// The zoom file is the whole photo, not the part cropped for the tile
		zoomImage.src = source.dataset.zoom;
		zoomImage.width = source.dataset.zoomWidth;
		zoomImage.height = source.dataset.zoomHeight;
		zoomImage.style.setProperty('--natural', source.dataset.zoomWidth);
		zoomImage.alt = source.alt;
		zoomText.textContent = source.alt;
	}

	track.addEventListener('click', function (event) {
		var button = event.target.closest('.tile button');
		if (!button) return;
		// detail is 0 when the click came from the keyboard
		if (event.detail && (dragged || performance.now() - pressedAt > HOLD)) return;

		// Focus stays on the photo only for keyboard users: it stops the gallery
		blurOnClose = event.detail ? button : null;
		show(Array.prototype.indexOf.call(track.children, button.parentNode) % originals.length);
		var from = button.getBoundingClientRect();
		zoom.showModal();

		if (!reduceMotion.matches && zoomImage.animate) {
			var to = zoomImage.getBoundingClientRect();
			var x = from.left + from.width / 2 - (to.left + to.width / 2);
			var y = from.top + from.height / 2 - (to.top + to.height / 2);
			zoomImage.animate([
				{ transform: 'translate(' + x + 'px,' + y + 'px) scale(' + from.width / to.width + ')' },
				{ transform: 'none' }
			], { duration: 260, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' });
		}
	});

	zoom.addEventListener('click', function (event) {
		var button = event.target.closest('button');
		if (!button) {
			if (event.target !== zoomImage) zoom.close();
			return;
		}
		if (button.dataset.zoom === 'prev') show(current - 1);
		else if (button.dataset.zoom === 'next') show(current + 1);
		else zoom.close();
	});

	zoom.addEventListener('keydown', function (event) {
		if (event.key === 'ArrowLeft') show(current - 1);
		if (event.key === 'ArrowRight') show(current + 1);
	});

	zoom.addEventListener('close', function () {
		if (blurOnClose) blurOnClose.blur();
	});

	/* Start */

	if ('IntersectionObserver' in window) {
		new IntersectionObserver(function (entries) {
			onScreen = entries[entries.length - 1].isIntersecting;
		}).observe(track);
	}
	reduceMotion.addEventListener('change', function () { setPaused(reduceMotion.matches); });
	window.addEventListener('resize', measure);
	setPaused(paused);
	measure();
	requestAnimationFrame(frame);
})();
