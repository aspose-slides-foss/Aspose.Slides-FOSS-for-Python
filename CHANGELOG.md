# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
uses a CalVer version scheme — `YY.M.PATCH`, matching the other language editions of the library.

## [Unreleased]

The latest release on PyPI is `26.8.0`, and **none of the changes below are in it.** They are on the
default branch and will go out in the next release.

The theme of this entry is that the library now writes packages other software can read. Several of
the defects it repairs were invisible to the test suite, because a test that reads a value back
through the same library that wrote it agrees with a writer that is wrong. The new conformance suite
unzips the file instead.

**If you built against an earlier commit, read *Changed* first — calls that used to succeed now
raise, and files this version writes are not byte-identical to the ones the last one wrote.**

### Changed

- **The six PowerPoint formats produce genuinely different packages.** `save(path,
  SaveFormat.POTX)` and its siblings previously wrote a package whose `/ppt/presentation.xml` was
  still declared as a *presentation*, so the file contradicted its own extension and PowerPoint
  reported "PowerPoint can't open this file because its file extension has changed". Each of `PPTX`,
  `PPTM`, `PPSX`, `PPSM`, `POTX` and `POTM` now declares its own main-part content type. An ordinary
  `.pptx` save is unaffected *by this change* — `PPTX` declares the content type it always did. It is
  not byte-for-byte identical to what the previous version wrote, because two of the changes below
  rewrite `docProps/core.xml` and `docProps/app.xml` on every save.
- **A refused save says what to ask for instead.** Saving to one of the fourteen `SaveFormat` values
  this library does not write still raises `ValueError`, as it always has, but the message now names
  the seven that do work: `Export format 'Pdf' is not supported; this library writes Md, Potm, Potx,
  Ppsm, Ppsx, Pptm, Pptx`.
- **Assigning to a property an object does not have raises `AttributeError`** instead of being
  accepted and silently discarded, so a misspelt property name fails where it is written:
  `AutoShape has no property 'definitely_not_a_property'; the assignment would have been accepted and
  then silently discarded`. Names beginning with an underscore are unaffected. This is the change
  most likely to surface a latent bug in existing code — an assignment that never did anything now
  says so.
- **The same check now covers the objects most code touches first.** It was at first applied to
  shapes and the format objects only, and `Presentation`, `Slide`, `LayoutSlide`, `MasterSlide`,
  `NotesSlide`, `TextFrame`, `Paragraph`, `Portion`, `Cell`, `SlideShowTransition` and `Hyperlink`
  still accepted a misspelt name — `portion.txt = "Hello"` succeeded and wrote nothing. Each of
  them now raises `AttributeError` in the same way. Code that stored its own public attributes on
  these objects must use a name beginning with an underscore, or keep the data elsewhere.
- **`line_format` and `three_d_format` on a group shape return `None`.** `CT_GroupShapeProperties`
  has no outline and no 3-D element, and setting either produced a file PowerPoint refuses to open
  from a call that reported success. The assignment now fails where it is made rather than at the far
  end of a save. Shapes *inside* a group are unaffected and keep both.
- **`dcterms:modified` is stamped on every save.** It was previously updated only if the caller had
  touched `document_properties` for some other reason, so an ordinary save left the bundled
  template's build date in place and the file claimed it had not been modified since.
- **`docProps/app.xml` is regenerated on save.** It was copied from the bundled template and never
  recomputed, so every deck reported one slide, zero paragraphs and the template's own slide title
  whatever it actually contained. The counts and the slide titles are now read back out of the
  package after it is written.
- **A comment reply is written as a threaded comment.** It was previously written as a `parentCmId`
  attribute, which is not in the schema, which no consumer reads, and which did not reach the file
  anyway — so a reply was saved as a second, unrelated comment. Replies now go to
  `ppt/threadedComments/` and `ppt/authors.xml`, alongside the classic list, which is still written
  for older readers with its replies linked through the `p15:threadingInfo` extension.
- **Source-incompatible:** `IHyperlinkContainer` was an empty abstract base class and now declares
  `hyperlink_click`, `hyperlink_mouse_over` and `hyperlink_manager` as abstract properties, and
  `IHyperlink` declares `target_slide`. A third-party class inheriting from either without defining
  them all no longer instantiates — at construction, not at assignment, which is
  the point: the interface now states what implementing it means. Likewise `IShape.placeholder`,
  `IShape.is_text_holder` and the new `IShape.add_placeholder` and `IShape.remove_placeholder` are
  abstract, and so are the new `IPresentation.videos` and `IShapeCollection.add_video_frame`.
- **Transitions introduced in PowerPoint 2010 and later are written inside `mc:AlternateContent`**,
  as PowerPoint writes them. The 35 transition types whose element is outside the ECMA-376
  namespace — Vortex, Ripple, Cube, Curtains, Morph and the rest of the `p14`, `p15` and `p159`
  types — were written bare inside `p:transition`, where a reader that does not know the extension
  has no fallback and the Open XML SDK rejects Morph outright. Each now goes in an `mc:Choice` that
  requires its namespace, with a `p:fade` in `mc:Fallback` carrying the same speed and advance
  settings. The 21 standard transitions are written as before. Code that inspects the slide XML
  directly will find these transitions one level deeper.
- **`TransitionType.BOX` writes a different element, and some files read back a different type.**
  `BOX` was written as `p14:prism isContent="1"`, which is what PowerPoint writes for *Rotate*; it
  is now `isInverted="1"`, PowerPoint's Box. Reading a file, `p14:prism isContent="1"` — including
  every Box this library wrote before — now reads as `TransitionType.ROTATE`, which is how PowerPoint
  itself shows it. A file an earlier version wrote with `ORBIT` or `ROTATE` — the bare `p14:orbit`
  or `p14:rotate` element — now reads as `TransitionType.NONE`, matching PowerPoint, which showed no
  transition for those files.
- **Hyperlink setters take only a `Hyperlink`, and its constructor has no `tooltip` or
  `target_frame` keyword.** On an earlier commit, `hyperlink_click` and `hyperlink_mouse_over`
  accepted a plain URL string, and `Hyperlink(url, tooltip=…, target_frame=…)` took both as
  keywords. Neither form is part of the API this library implements. A string now raises `TypeError` — write `Hyperlink("https://…")` — and the tooltip
  and frame are set through the properties: `link.tooltip = "…"`, `link.target_frame = "…"`.

### Added

- **Removing layout slides.** `presentation.layout_slides.remove_unused()` removes every layout slide
  that no slide uses and keeps the slides and the layouts they use; on `master.layout_slides` it does
  the same for one master. Single layouts are removed with `layout.remove()`,
  `layout_slides.remove(layout)` and `master.layout_slides.remove_at(index)`. A layout that a slide
  uses is refused with `RuntimeError`, and `remove()` ignores a layout that is not in the collection.
  The layout's part, its relationships and its entry in the master go with it, and a picture nothing
  else uses is left out of the saved file. These methods are abstract in `ILayoutSlide`,
  `ILayoutSlideCollection` and `IMasterLayoutSlideCollection`.
- **Slide size.** `Presentation.slide_size` returns a `SlideSize` with `size` (points), `type`
  (`SlideSizeType`) and `orientation` (`SlideOrientation`, settable). `set_size(type, scale_type)`
  applies one of 16 presets and keeps the current orientation; `set_size(width, height, scale_type)`
  sets any size in points and makes the type `CUSTOM`. With `SlideSizeScaleType.ENSURE_FIT` or
  `MAXIMIZE`, slides are scaled uniformly and centred, layouts and masters are stretched to the new
  size, and font sizes, indents, tab stops, table metrics and text insets follow. Changing the
  orientation swaps width and height and scales with `ENSURE_FIT`. Notes slides are unchanged. The
  type is written to `p:sldSz/@type`, and on save `PresentationFormat` in `docProps/app.xml` is set
  to the preset's name, so a file whose label disagrees with its preset gets the label corrected; a
  custom size keeps the label the file already had. A new deck reports `WIDESCREEN`, 960 × 540
  points.
- **Hyperlinks on text portions and on whole shapes**, on click and on mouse over. The properties
  existed and stored a value; nothing wrote it, so the link was simply absent from the file. A link
  is now written inside `a:rPr` for a portion — `a:hlinkClick` or `a:hlinkMouseOver` — and inside
  `p:cNvPr` for a shape, where `CT_NonVisualDrawingProps` names the mouse-over element
  `a:hlinkHover`. Each carries an `r:id` resolving to an external relationship in the owning part's
  `.rels`. Assigning `None` removes the element and the relationship together.
- **Hyperlinks that jump to another slide.** `Hyperlink(slide)` links to a slide of the same
  presentation, and `Hyperlink.target_slide` returns it — the same `Slide` object
  `presentation.slides` holds, including for links read from a file. The link is written with
  `action="ppaction://hlinksldjump"` and an internal `slide` relationship; links from one slide to
  the same target share one relationship, which is removed with the last link that uses it. Removing
  a slide removes the links to it from the other slides, layouts and masters, and cloning a slide
  keeps its slide links within the presentation but drops them when the clone goes to another
  presentation, which does not have the target. Linking to a slide of *another* presentation raises
  `ValueError`: a slide jump needs a relationship to a slide in the same file, and a jump without one
  is a file PowerPoint has to repair. Clone the slide in with `slides.add_clone()` and link to the
  clone instead. A `ppaction://hlinksldjump?num=N` link already in a file is still read, as slide N.
- **`HyperlinkManager`**, through `shape.hyperlink_manager` and `portion_format.hyperlink_manager`,
  with `set_external_hyperlink_click(url)` and `set_internal_hyperlink_click(slide)`. Each sets the
  click link and returns it; `set_internal_hyperlink_click(None)` sets a link that does nothing
  (`ppaction://noaction`).
- `Hyperlink(None)` and `Hyperlink("")` give a link without a target, written as a bare
  `a:hlinkClick`. A link read from a file reports `external_url` as `None` when it has no URL, and
  `tooltip` and `target_frame` as `""` when the file does not set them.
- **`Hyperlink.tooltip` and `Hyperlink.target_frame` are settable**, written as the `tooltip` and
  `tgtFrame` attributes of the link element. A change reaches the file whether it is made before
  the link is assigned or after — through the object that was assigned, through the link a getter
  or `HyperlinkManager` returns, and on every shape the same object was assigned to. Setting `""` or
  `None` removes the attribute. A link object that has since been replaced on its shape no longer
  changes the file.
- **`Shape.placeholder` returns a `Placeholder` for a placeholder shape**, and `None` for any other
  shape; it returned `None` for every shape before, and there was no `Placeholder` class or
  `PlaceholderType` / `PlaceholderSize` enumeration. A slide's title or body can now be found by
  looping over its shapes:

  ```python
  title = next(s for s in slide.shapes
               if s.placeholder and s.placeholder.type == PlaceholderType.TITLE)
  ```

  The values are read from the shape's own `p:ph` element, without inheriting anything from the
  layout or master, so a content placeholder that carries only an index reads as `OBJECT`.
  Attributes the element leaves out read as the schema defaults (`OBJECT`, index 0, `HORIZONTAL`,
  `FULL`), as do values the schema does not allow; an index outside the unsigned 32-bit range wraps
  into it. Any shape kind can be a placeholder, including pictures, tables, connectors and groups —
  `GroupShape` and `Connector` returned `None` unconditionally. Two reads of the same shape give
  equal `Placeholder` objects; placeholders of different shapes are never equal, even with the same
  values. `Placeholder` is read-only and has no public constructor.
- **`Shape.is_text_holder` answers whether the shape is a placeholder.** It returned `None` for most
  shapes and `False` for connectors and groups, so it was never true. A text holder is a placeholder
  shape of any kind — a picture, chart or table placeholder included — whether or not it holds any
  text; a shape that is not a placeholder is never one, however much text it contains, so
  `shape.is_text_holder == (shape.placeholder is not None)`.
- **`Shape.add_placeholder(placeholder)` makes a shape a placeholder.** It copies the type, index,
  orientation and size of another placeholder, so a picture added over an empty picture
  placeholder can take its place before the empty one is removed:

  ```python
  empty = next(s for s in slide.shapes
               if s.placeholder and s.placeholder.type == PlaceholderType.PICTURE)
  frame = slide.shapes.add_picture_frame(ShapeType.RECTANGLE, empty.x, empty.y,
                                         empty.width, empty.height, image)
  frame.add_placeholder(empty.placeholder)
  slide.shapes.remove(empty)
  ```

  Before, a shape could not be made a placeholder, so the picture stayed a separate shape and the
  placeholder stayed empty. The source may be a placeholder of any slide, layout, master or
  presentation, and is not changed; its custom-prompt flag is copied too, but not the elements
  inside its `p:ph`. Values are written as the source reads them, leaving out the schema defaults.
  The shape keeps its own position, size and content, and any shape kind can take a placeholder,
  on a slide, layout or master. On a shape that already is a placeholder, the placeholder is changed
  in place, and a `Placeholder` read from it earlier shows the new values. The method returns the
  shape's placeholder. A shape inside a group cannot be a placeholder: that raises `RuntimeError`.
  An argument that is not a placeholder, `None` included, raises `TypeError` and leaves the shape
  unchanged. The method does not check that PowerPoint accepts the result, and PowerPoint refuses to
  open a file with a connector or a group that is a placeholder, or with a header or slide-image
  placeholder on a slide: those two types belong on notes and handout pages.
- **`Shape.remove_placeholder()` makes a placeholder an ordinary shape.** Only the placeholder goes:
  the shape keeps its name, text and everything it sets itself, on a slide, layout or master, a
  group's children included. Nothing it inherited from the layout is copied into it, so a shape that
  took its position from the layout — a slide's title, typically — has no position of its own
  afterwards and reads as 0, 0, 0 × 0; set `x`, `y`, `width` and `height` if it should stay where it
  was. A `Placeholder` read before keeps its values. On a shape that is not a placeholder it does
  nothing.
- **Video frames: `Presentation.videos.add_video()` embeds a video and
  `ShapeCollection.add_video_frame()` places it on a slide.** The picture shown before playback is
  the frame's picture, set through `picture_format`:

  ```python
  with open("clip.mp4", "rb") as fh:
      video = prs.videos.add_video(fh.read())
  frame = prs.slides[0].shapes.add_video_frame(50, 50, 320, 240, video)
  with open("cover.png", "rb") as fh:
      frame.picture_format.picture.image = prs.images.add_image(fh.read())
  ```

  Before, a video could not be added, and a video in a loaded deck came back as a plain
  `PictureFrame`; it now reads as a `VideoFrame` whose `embedded_video` is a `Video` of
  `presentation.videos`, with its `content_type` and `binary_data`. `add_video` takes `bytes`, a
  stream with a `LoadingStreamBehavior`, or a `Video`, from this presentation or another, whose
  data it copies; adding data the collection already holds returns the video already there. The
  content type is read from the data: MP4 and QuickTime (`video/mp4`), Windows Media
  (`video/x-ms-wmv`) and AVI (`video/avi`) are recognised, anything else is stored as
  `video/unknown`, which PowerPoint opens but may not play. `frame.embedded_video = other` changes
  the video. A video is written into the file only once a frame shows it, and two frames of one
  video share its data. A frame given no cover shows a vector picture saying "No Image". A
  video of another presentation, given to `add_video_frame` or to `embedded_video`, raises
  `RuntimeError` until it is added to this one; anything that is not a `Video`, `None` included,
  raises `TypeError`. Not implemented: playback settings (play mode, volume, looping, rewinding,
  full screen, hiding), trimming, captions and linked videos. No playback timing is written, so
  PowerPoint plays a new frame when it is clicked, at its default volume. A linked video in a
  loaded deck reads as a `VideoFrame` whose `embedded_video` is `None`.
- **Audio frames: `Presentation.audios.add_audio()` embeds a sound and
  `ShapeCollection.add_audio_frame_embedded()` places it on a slide; `AudioFrame.play_mode` sets
  when it plays.**

  ```python
  with open("intro.mp3", "rb") as fh:
      audio = prs.audios.add_audio(fh.read())
  frame = prs.slides[0].shapes.add_audio_frame_embedded(50, 50, 40, 40, audio)
  frame.play_mode = AudioPlayModePreset.AUTO    # starts when the slide opens
  ```

  Before, a sound could not be added, and a sound in a loaded deck came back as a plain
  `PictureFrame`; it now reads as an `AudioFrame` whose `embedded_audio` is an `Audio` of
  `presentation.audios`, with its `content_type`, `binary_data` and `get_stream()`. `add_audio`
  takes `bytes`, a stream with or without a `LoadingStreamBehavior`, or an `Audio`, from this
  presentation or another, whose data it copies; adding data the collection already holds returns
  the sound already there. The content type is read from the data: WAV (`audio/wav`) and Windows
  Media (`audio/x-ms-wma`) are recognised, MP3 and M4A keep their extension and are stored as
  `audio/unknown`, as is anything else. `audio.content_type` can be changed. `add_audio_frame_embedded`
  takes an `Audio` or a stream, which it adds to `presentation.audios` first; the frame shows a
  vector speaker icon, which `picture_format` replaces. `play_mode` takes the five
  `AudioPlayModePreset` values: `AUTO` adds a play effect after the slide's other effects,
  `IN_CLICK_SEQUENCE` one that waits for the next click, `ON_CLICK` one that clicking the sound
  starts, `ALL_SLIDES` plays it automatically across the slides that follow, and `MIXED` removes the
  play effects. Setting it again replaces the effect, on a slide, layout or master, inside a group
  too. It reads the mode back from the slide's effects: `MIXED` for a sound nothing plays, or whose
  play effects disagree, and `ALL_SLIDES` reads back as `AUTO`. A sound plays at PowerPoint's
  default volume. A sound of another presentation, given to `add_audio_frame_embedded` or to
  `embedded_audio`, raises `RuntimeError` until it is added to this one; anything that is not an
  `Audio` raises `TypeError`. A sound is written into the file only once a frame plays it, and
  sounds and videos share the `ppt/media/media{N}` numbering. Not implemented: volume, looping,
  rewinding, hiding during the show, fades, trimming, CD tracks, linked sounds, captions,
  `insert_audio_frame_embedded` and `play_across_slides`.
- **`IPresentation.audios` and `IShapeCollection.add_audio_frame_embedded` are abstract members of
  their interfaces.** A class implementing either interface outside this library must now provide
  them.
- **`ChartSeries.format` colours and outlines a series.** It returns the same `Format` that chart
  titles, legends and the plot area use: `format.fill` fills the series' bars, slices or areas,
  `format.line` sets its outline or, for a line or scatter series, the line itself, and
  `format.effect` and `format.effect_3d` give it effects and a 3-D format:

  ```python
  series = chart.chart_data.series
  series[0].format.fill.fill_type = FillType.SOLID
  series[0].format.fill.solid_fill_color.color = Color.red
  series[1].format.line.fill_format.fill_type = FillType.SOLID
  series[1].format.line.fill_format.solid_fill_color.color = Color.blue
  series[1].format.line.width = 3
  ```

  Before, a series had no format, and its colours came only from the chart style. The format is
  written into the series in every chart type, and only once something is set: reading an untouched
  series' format writes nothing. A series' format in a loaded deck reads back, and stays with its
  series when other series are added or removed. `IChartSeries.format` is a new abstract member: a
  class implementing `IChartSeries` outside this library must now provide it.
- **`ChartData.set_range()` rebuilds a chart from a range of its workbook.** Before, it stored the
  formula and the chart kept its old data. Each column of the range is now a series; the first row
  names the series when it holds text and no numbers, and the first column holds the categories when
  it does too. In a scatter or bubble chart the first column holds every series' X values, and a
  bubble series takes its sizes from the column after its Y values:

  ```python
  wb = chart.chart_data.chart_data_workbook
  for r, row in enumerate([[None, "North", "South"], ["Q1", 12, 8], ["Q2", 15, 9]]):
      for c, value in enumerate(row):
          if value is not None:
              wb.get_cell(0, r, c, value)
  chart.chart_data.set_range("Sheet1!$A$1:$C$3")
  ```

  The chart's series take the new columns in order and keep their type and format; a series added
  for an extra column takes the type of the last one, and series left without a column are removed.
  The series and categories then read the cells, so editing a cell changes the chart, and
  `get_range()` gives the cells they use. The formula names its sheet (`'My data'!A1:C3` quotes a name
  with a space); a formula without one raises `ValueError`, and a range with no numbers in it, or on a
  sheet the workbook does not have, raises `RuntimeError`.
- **`ChartData.write_workbook_stream()` replaces a chart's embedded workbook** with the one a binary
  stream holds, such as an `io.BytesIO` or a file opened with `"rb"`, read from its start. Bind the
  chart to it with `set_range()`. A stream that holds no workbook raises `ValueError`, and bytes
  rather than a stream raise `TypeError`.
- **A conformance test suite** — 335 tests that write a file through the public API, open it as a ZIP
  archive and assert on the XML inside, never asking the library to read its own output back. See
  `tests/conformance/README.md`.
- **A `py.typed` marker.** The package declared `Typing :: Typed` and shipped no marker, so every
  type checker read it as untyped and inferred `Any` throughout — `mypy` reported "module is
  installed, but missing library stubs or py.typed marker". The marker now ships, so the annotations
  that are there reach a consumer's type checker. **Coverage is partial**: roughly two thirds of the
  parameters and of the return types carry an annotation, and some of the most-used entry points do
  not — `Presentation.save` is `(*args, **kwargs) -> None`, `IImageCollection.add_image` and
  `ShapeCollection.add_picture_frame` take unannotated parameters. An unannotated parameter degrades
  to `Any` rather than to an error, so the marker does not make a consumer's checker fail; it does
  mean "no annotation" now reads as `Any` rather than as "this package has no type information".
  CI runs `mypy` over the package and fails if the error count grows, so the gap closes and does not
  widen.
- **A source distribution whose tests can actually be run.** setuptools collected `tests/test_*.py`
  by itself but not `conftest.py`, not the conformance suite and not the binary fixtures, so the
  sdist shipped a suite that could not even be collected.
- **Continuous integration** — the full suite on Linux and Windows across Python 3.10 to 3.14,
  a `mypy` run that fails if the error count rises above the recorded baseline, then a build of both
  distributions, `twine check --strict`, an assertion that the wheel and sdist contain the data files
  and the documents the metadata and the README imply, a second run of the suite against the
  *installed* wheel, and a CycloneDX SBOM.
- **A floor under the conformance suite.** Deleting `tests/conformance/test_*.py` used to leave every
  job green: the rest of the suite passed, the exit code was 0, and nothing said the tests that read
  the produced package were gone. `tests/test_conformance_suite_is_present.py` now collects that
  directory and fails if the count has dropped.
- **A release workflow** using PyPI Trusted Publishing with PEP 740 attestations rather than a
  long-lived API token. See `PUBLISHING.md`.
- **Community documentation** — this changelog, `CONTRIBUTING.md`, `SECURITY.md`,
  `CODE_OF_CONDUCT.md`, issue forms and a pull request template.

### Fixed

- **Layout slides come in the order PowerPoint shows them.** `presentation.layout_slides` and
  `master.layout_slides` followed the order of the master's relationships, which carries no meaning,
  instead of its `p:sldLayoutIdLst`. Code that picks a layout by index may get a different one: in a
  new presentation `layout_slides[0]` is now *Title Slide*.
- **`presentation.layout_slides` read before `masters.add_clone()` lists the cloned layouts.** It kept
  the layouts it had when it was first read.
- **`presentation.images` no longer lists the video and audio files of a deck.** They share
  `ppt/media/` with the pictures, and were listed as images with the content type
  `application/octet-stream`.
- **Editing a loaded chart's data no longer strips its series' colours.** Once a loaded chart's
  data was changed, it was written again from the data alone, and every series lost the fill and
  outline the file gave it. They are now kept.
- **Reading a slide's shapes again no longer undoes edits to its charts.** Each read made a new copy
  of every chart from the file as it was opened, and the copy was saved last, over the edited chart:
  `slide.shapes[0].chart_data.series[0].data_points[0].value.data = 9`, followed by any other
  `slide.shapes` read, saved the old value. A chart read again now shares the edited data.
- **A chart with a series that has no name opens.** Loading one raised `AttributeError`.
- **A chart value read from a workbook cell is the cell's value.** `value.data` returned the cell
  object, and setting it stored the number beside the cell, so the chart kept the old one; it now
  reads and writes the cell. An empty cell is written as a gap rather than as 0, and text in a value
  cell as 0 rather than failing the save.
- **A sheet name with a space or punctuation is quoted in a chart's formulas.** `My data!$B$1` is
  not a formula PowerPoint or Excel can resolve; `'My data'!$B$1` is.
- **A loaded chart's empty categories keep their places.** A category with no cached point was
  dropped, which moved every later category onto the wrong data point.
- **Chart types that share their XML element are written and read back as themselves.** Line and
  line with markers, pie and exploded pie, doughnut and exploded doughnut, and the scatter and radar
  variants differ only in what each series says. The library did not write it, so a `LINE` chart was
  drawn with markers and curved lines, straight- and smooth-line scatter charts with markers, and an
  `EXPLODED_DOUGHNUT` as a solid pie; nor did it read it, so `LINE_WITH_MARKERS`, `EXPLODED_PIE`,
  `EXPLODED_PIE_3D`, `EXPLODED_DOUGHNUT` and `SCATTER_WITH_STRAIGHT_LINES_AND_MARKERS` came back as
  another type. A series of a type without markers now has its marker symbol set to
  `MarkerStyleType.NONE`, a line series is straight unless its file smooths it, and each series is
  read back with its own type: a chart whose series differ, after `series.type` changed one of them,
  reads as `SERIES_OF_MIXED_TYPES`. Giving a series markers, or a markers-only scatter series a line,
  makes it the type with them.
- **Radar charts open in PowerPoint.** `RADAR` was written with `radarStyle="radar"`, which is not a
  value the schema allows, and PowerPoint refused the file.
- **Doughnut charts have a hole.** No hole size was written, and PowerPoint drew every doughnut as a
  pie; new doughnut charts get the 50% hole other software writes.
- **A new scatter chart with markers draws only markers.** `ChartType.SCATTER_WITH_MARKERS` drew a
  line between the points, like `SCATTER_WITH_STRAIGHT_LINES_AND_MARKERS`. Its series now have a line
  with no fill, which `series.format.line` reads as `FillType.NO_FILL` and can replace. A series given
  that type later gets the same line, and loses it when its type changes again.
- **`EffectType.MEDIA_PLAY`, `MEDIA_PAUSE` and `MEDIA_STOP` effects do something.** They were
  written with no command, so PowerPoint kept the effect but it neither played, paused nor stopped
  the media. They now carry `playFrom(0.0)`, `togglePause` and `stop`.
- **The first `AFTER_PREVIOUS` effect of a slide starts with the slide.** It was given a 0.5-second
  delay meant for an effect that follows another.
- **Reading a slide's main sequence no longer produces a file PowerPoint refuses.** Reading
  `slide.timeline.main_sequence` on a slide with no animation created an empty sequence, and removing
  the last effect left one; an empty time node list is invalid, and PowerPoint would not open the
  file. Sequences, groups and timing trees with nothing in them are now left out on save.
- **Removing a shape removes its animation.** `shapes.remove()`, `remove_at()` and `clear()` left the
  shape's effects, the interactive sequences its clicks started and its media node behind, pointing
  at a shape that was gone, and PowerPoint would not open the file. They now go with the shape, a
  removed group's children included.
- **`layout_slide.timeline` and `master_slide.timeline` can be used.** Adding an effect to either
  raised `AttributeError`.
- **The timing tree is written where the schema puts it.** It was appended after a slide's,
  layout's or master's `p:extLst`; it now comes before it, and before a layout's or master's
  `p:hf` and a master's `p:txStyles`.
- **Graphic frames lock correctly.** The element was written as `a:graphicFrameLocking`, which is the
  name of the *type*, not of the element `CT_NonVisualGraphicFrameProperties` accepts. Every table
  and every chart was schema-invalid, and because PowerPoint tolerates an unknown element and
  discards it, no frame was ever actually locked against grouping. It is now `a:graphicFrameLocks`.
- **A newly enabled effect carries the attributes the schema requires.**
  `enable_outer_shadow_effect()` and its siblings inserted an empty element and stopped —
  `<a:outerShdw/>` with no colour, `<a:softEdge/>` with no `rad`, `<a:prstShdw/>` with no `prst`,
  `<a:fillOverlay/>` with no blend and no fill. PowerPoint refuses the whole file rather than
  ignoring an incomplete effect, so a deck carrying only an enabled outer shadow would not open. An
  effect that already exists is left exactly as the caller configured it.
- **Setting any 3-D property writes a complete `a:scene3d`.** `CT_Scene3D` requires both a camera and
  a light rig; touching only the camera produced a scene with no light rig, and setting depth,
  extrusion height or contour width wrote `a:sp3d` with no scene at all, so the shape had no camera
  and no lighting and rendered flat.
- **Lazily created children are inserted at their position in the schema sequence.** These types are
  `xsd:sequence`, and children were appended in the order the caller happened to set the properties —
  so the same formatting expressed in a different order produced a valid file or an invalid one. For
  `a:rPr`, five of the six orderings of latin font, highlight and fill were invalid. One table of
  ECMA-376 sequences now covers text character properties, shape properties, line properties, table
  cell and table properties, background properties, `a:scene3d` and group shape properties.
- **`p:transition` is written after `p:clrMapOvr`**, the position `CT_Slide` gives it.
- **A shape's mouse-over hyperlink is named `a:hlinkHover`.** It was written as `a:hlinkMouseOver`,
  which is the correct name for the same link inside run properties but not inside
  `CT_NonVisualDrawingProps`, so PowerPoint read no mouse-over action from the shape at all. Text
  portions keep `a:hlinkMouseOver`, which is right there.
- **A group shape gets the `p:grpSpPr` element `CT_GroupShapeProperties` defines**, a shorter sequence
  than the one for an ordinary shape. Without an entry for it, a lazily created fill or effect landed
  wherever the caller's order put it: 22 of the 24 permutations of setting a fill, an outline, an
  effect and a depth on a group produced an out-of-sequence `p:grpSpPr`; none now does.
- **A slide's threaded comment part is reused instead of orphaned on every save.** A presentation
  with one comment, saved four times, ended up with four `ppt/threadedComments/` parts, three of them
  unreferenced — and because each orphan carried its own content-type `Override`, nothing dangled and
  no consistency check objected. Worse, deleting a comment left its text in the shipped package in
  full, in a part nothing points at. Emptying the comment list now removes the part, its `Override`
  and its relationship, and any thread part no relationship names is cleaned up on save — so opening
  and re-saving a package that already carries orphans repairs it.
- **3-D bevels and colours survive whatever order they are set in.** `bevel_top`, `bevel_bottom`,
  `extrusion_color` and `contour_color` each create a child of `a:sp3d`, and each was appended, so
  the file took the order the caller happened to use. `CT_Shape3D` is a sequence — `bevelT`,
  `bevelB`, `extrusionClr`, `contourClr` — and 23 of the 24 possible orders were invalid: setting the
  contour colour before the top bevel gave a shape that PowerPoint shows with no bevels and a white
  extrusion. The four children now go where the schema puts them, whatever the order of the calls.
- **A text warp survives an autofit set before it.** `text_frame_format.autofit_type` and
  `.transform` appended their elements to `a:bodyPr`, whose `CT_TextBodyProperties` sequence puts the
  warp first, then the autofit, then the 3-D text elements. Setting the autofit before the warp — or
  either of them after `three_d_format` — wrote an out-of-sequence `a:bodyPr`, 20 of the 24 orders
  of those settings, and PowerPoint kept the autofit and showed the text unwarped. Both elements are
  now inserted at their schema position.
- **A text effect survives formatting set before it.** `portion_format.effect_format` created
  `a:effectLst` by the rule for shape properties — before any 3-D element, otherwise at the end — so
  in run properties it landed after the highlight, underline, fonts or hyperlink already set there.
  `CT_TextCharacterProperties` puts the effect list before all of those; 96 of the 120 orders of
  five common run settings were invalid, and a shadow enabled after the font was dropped by
  PowerPoint. The effect list now goes where its container's sequence puts it, for run properties,
  shape properties and the others alike.
- **The Orbit, Rotate and Box transitions are the ones PowerPoint shows.** `TransitionType.ORBIT`
  and `ROTATE` were written as `p14:orbit` and `p14:rotate`, which the PowerPoint 2010 namespace
  does not define, so PowerPoint showed no transition at all; `BOX` was written the way PowerPoint
  writes Rotate. PowerPoint writes all four of Cube, Rotate, Box and Orbit as one `p14:prism`
  element told apart by `isContent` and `isInverted`, and the library now writes exactly what
  PowerPoint does for each.
- **Setting a transition on a slide opened from a PowerPoint file replaces the one it had.**
  PowerPoint saves every transition inside `mc:AlternateContent`, which the library did not look
  inside: the slide's transition read as `NONE`, and setting a type added a second `p:transition`
  beside the existing one, which `CT_Slide` does not allow — PowerPoint refuses to open the result.
  The existing transition is now read, and setting a type replaces it, keeping its speed, advance
  settings and duration. The whole transition is replaced, so its sound action (`p:sndAc`) and
  extension list are not kept — as was already the case for a bare transition.

### Known limitations

Not defects, and not scheduled: rendering and conversion of any kind (PDF, HTML, XPS, images), the
binary `.ppt` family, OpenDocument, SmartArt, OLE objects, mathematical text, VBA macros, digital
signatures, encryption, action settings other than external hyperlinks and jumps to a slide, and
presentation sections. The README lists these with the detail.

`three_d_format.depth` writes the shape's z position (`a:sp3d/@z`), which PowerPoint does not show
as extrusion depth. Extrusion depth is a separate setting, `three_d_format.extrusion_height`
(`@extrusionH`).

[Unreleased]: https://github.com/aspose-slides-foss/Aspose.Slides-FOSS-for-Python/commits/main
