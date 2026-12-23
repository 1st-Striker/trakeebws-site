The Showroom page

Every folder in "showroom" is a group on the Showroom page. The folder name is the
group's title. No code is needed:

1. Put photos straight into a group's folder, or make a new folder for a new group.
   Any file name works. JPG, PNG and WebP; save iPhone HEIC photos as JPG first.
2. Optional: describe them in main.txt in the same folder, one line per photo:
       image name = caption = description
   The description can be left out. Photos appear in the order of these lines,
   and photos without a line come after them.
3. Push to main (or upload the files on github.com). GitHub then updates the
   Showroom page by itself after a minute or two: see the Actions tab.

To choose the order of the groups, start folder names with a number, such as
"1 - Architectural models". The number is not shown on the website.
To see the page on your own computer first, run: python tools/update_showroom.py
GitHub adds its own commit after yours, so pull before you push again.
Everything in this project is public, so remove the location from phone photos.


Changing the photos on the home page

1. Add or replace photos:
   - Gallery: images/gallery, named 1.jpg to 15.jpg. Gaps in the numbers are fine.
   - Services: images/services, named 3d-printing.jpg, product-design.jpg and
     prototyping.jpg.
   JPG, PNG and WebP work. About 1600 pixels wide or more looks best.
   Everything in this project is public, so remove the location from phone photos
   before you add them.
2. For gallery photos, describe each one in images/gallery/captions.txt.
3. Run: python tools/update_images.py
   The website does not change until this has been run and committed.
   It picks a tile size for each photo, crops it and updates index.html.
   It needs Python and Pillow (pip install pillow).

Do not edit images/built by hand: the script rewrites it.


Directive by HTML5 UP
html5up.net | @ajlkn
Free for personal and commercial use under the CCA 3.0 license (html5up.net/license)


A simple single pager built around an angular motif (powered by SVG awesomeness).
Should work great for a landing page. Also includes default styling for a bunch of
standard page elements (uncomment the huge block of commented-out HTML to see it).

Demo images* courtesy of Unsplash, a radtastic collection of CC0 (public domain) images
you can use for pretty much whatever.

(* = Not included)

Feedback, bug reports, and comments are not only welcome, but strongly encouraged :)

AJ
aj@lkn.io | @ajlkn

PS: Not sure how to get that contact form working? Give formspree.io a try (it's awesome).


Credits:

	Demo Images:
		Unsplash (unsplash.com)

	Icons:
		Font Awesome (fontawesome.io)

	Other:
		jQuery (jquery.com)
		Responsive Tools (github.com/ajlkn/responsive-tools)

Further updates
Add continuos grid image carosel
Refine images
Check JS and analytics
check the use of SAAS folder