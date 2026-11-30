---
title: Atelier
icon: material/camera-iris
---

# :material-camera-iris: Atelier

Atelier is the studio for making and adapting visual media. A commission can finish with an
illustration, a textured 3D model, a reusable motion clip, a video master, or a language edition
of an existing video.

## Start a commission

In the [brief](brief.md), name what you have, how it may be used, and what you want back. An image
can serve as a visual reference, appear as a shot in a cut, or be the accepted result of a
commission. A finished video can supply footage for a new edit or become the locked picture for a dub.

| Starting material | Requested finish |
| --- | --- |
| A source parable | An [illustration](assets.md) or a [narrated short](master.md) made with selected stills and captions |
| Sketches and visual references | An accepted [3D model and textures](assets.md), with a [visual package](package.md) if requested |
| An approved still or rigged model | Accepted [motion](motion.md), such as a loop, a rig-bound animation, or a shot to use in a cut |
| A finished educational video | [Slovak narration and captions](dubbing.md) for children, delivered as timed tracks or as a playable edition with the picture locked |

## The work

Use [direction](direction.md) to turn the brief into a visual language. [Assets](assets.md) makes
and reviews images, models, textures and other visual roles, including visual effects (VFX).
[Motion](motion.md) works with change across time. [Package](package.md) seals accepted
visual revisions for reuse.

For a finished video, [Video master](master.md) follows the storyboard, full timeline,
picture-bound sound, edit, mix, render and review. The [short-video recipes](short-video.md#what-a-colleague-can-order)
describe ways to prepare a cut, such as an illustrated story, animated lesson, or captioned
excerpt. The worked example follows a three-minute peer offer and includes a runnable local cut.

[Dubbing and language versions](dubbing.md) starts with a finished video. Atelier uses Dubber
to prepare timed dialogue and reviews the replacement against the source.

In the broader workspace design, the requested finish guides what opens for review. An asset
opens in a viewer suited to its form. A cut opens the timeline. A language edition opens the
source picture alongside the timed script, narration, and captions. See the
[Altar editor guide](../../divination/altar/atelier.md) for present controls and the
[illustrated-story workspace study](../../divination/altar/applications.md#cut-a-video-in-atelier)
for a worked caption edit.

## The requested finish

`atelier.studio` revision `7` adds `atelier.build_language_version@1` for accepted timed-language
assets or a dubbed video against locked picture. The revision-`6` score
`atelier.finish_video_master@1` finishes an accepted local `VideoMaster@1`. Atelier judges both
the language version and its fit in the picture. [Riffmaw](../riffmaw/) judges the musical work.
A private return and a [Broadcast distribution](../broadcast/distribution.md) each require
authority for their own recipient, purpose and effect.

Revision `7` retains the revision-`6` master score with its published identity and bindings.
It also retains reusable visual Patterns under their published identities. The visual-only
`atelier.build_visual_package@3` and `atelier.forge_visual_sequence@3` keep their revision-`5`
commission and facet bindings. Their requested finish can be an accepted still, accepted
motion or an approved immutable `VisualAssetBundle@1`, according to the selected score.
Finishing a still completes that Run. New motion or a video master may admit the retained
artifact in a forward Invocation. A score that cannot reach its declared boundary returns the
exact partial result or non-completion.

[Foundry](../foundry/) judges engine import and playability. A Product may bring several crafts
into one studio, and a Suite can commission and await work from several live owners.
[The studio example](../products-and-suites.md#atelier-riffmaw-and-broadcast)
[Implementation evidence](../../state-of-the-work.md#composition-portfolio-delivery)

## Revision continuity

??? info "Earlier designs and their exact successors"

    Revision `5` superseded revision `4`, advancing `atelier.build_visual_package` and
    `atelier.forge_visual_sequence` to `@3` with exact `ImageJob@2` and `VideoJob@2` Prism
    placements and pre-execution compound-facet authority. Revision `4` replaced
    `SyncCueMap@1` with `MusicCueMap@1`, routed returned sound by role, and advanced the
    former `@1` Patterns to `@2`. No Portfolio registry or Run used revisions `3` or `4`.
    Those historical references keep their meanings. The new master score has a separate
    identity and revision-`6` authority.

[Workflow](../../adr/28-workflow.md) · [Vision](../../adr/36-vision.md) · [Composition Portfolio](../index.md)
