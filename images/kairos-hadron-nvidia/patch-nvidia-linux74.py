#!/usr/bin/env python3
"""Patch NVIDIA R580 open-gpu-kernel-modules for Linux 7.4+ kernel API changes.

Linux 7.4 changes:
1. MM: VM_SPECIAL removed -> use (VM_IO | VM_DONTEXPAND | VM_PFNMAP | VM_MIXEDMAP);
       is_vm_hugetlb_page() renamed -> vma_is_hugetlb().
2. DRM: drm_plane_funcs.reset / drm_crtc_funcs.reset / drm_connector_funcs.reset
        replaced by .atomic_create_state with __drm_atomic_helper_*_state_init().
"""

import pathlib
import sys


def patch_file(path: pathlib.Path, replacements: list[tuple[str, str]]) -> None:
    text = path.read_text(encoding="utf-8")
    for old, new in replacements:
        if old not in text:
            sys.exit(f"ERROR: expected snippet not found in {path}:\n{old}")
        text = text.replace(old, new, 1)
    path.write_text(text, encoding="utf-8")
    print(f"Patched {path}")


def main() -> None:
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")

    # 1. nvidia-uvm/uvm_hmm.c
    patch_file(
        root / "kernel-open/nvidia-uvm/uvm_hmm.c",
        [
            (
                "(vma->vm_flags & VM_SPECIAL)",
                "(vma->vm_flags & (VM_IO | VM_DONTEXPAND | VM_PFNMAP | VM_MIXEDMAP))",
            ),
            (
                "is_vm_hugetlb_page(vma)",
                "vma_is_hugetlb(vma)",
            ),
        ],
    )

    # 2. nvidia-drm/nvidia-drm-crtc.c
    patch_file(
        root / "kernel-open/nvidia-drm/nvidia-drm-crtc.c",
        [
            (
                """static void nv_drm_plane_atomic_reset(struct drm_plane *plane)
{
    struct nv_drm_plane_state *nv_plane_state =
        nv_drm_calloc(1, sizeof(*nv_plane_state));

    if (!nv_plane_state) {
        return;
    }

    drm_atomic_helper_plane_reset(plane);

    /*
     * The drm atomic helper function allocates a state object that is the wrong
     * size. Copy its contents into the one we allocated above and replace the
     * pointer.
     */
    if (plane->state) {
        nv_plane_state->base = *plane->state;
        kfree(plane->state);
        plane->state = &nv_plane_state->base;
    } else {
        kfree(nv_plane_state);
    }
}""",
                """static struct drm_plane_state *nv_drm_plane_atomic_create_state(struct drm_plane *plane)
{
    struct nv_drm_plane_state *nv_plane_state =
        nv_drm_calloc(1, sizeof(*nv_plane_state));

    if (!nv_plane_state) {
        return ERR_PTR(-ENOMEM);
    }

    __drm_atomic_helper_plane_state_init(&nv_plane_state->base, plane);

    return &nv_plane_state->base;
}""",
            ),
            (
                "    .reset                  = nv_drm_plane_atomic_reset,",
                "    .atomic_create_state    = nv_drm_plane_atomic_create_state,",
            ),
            (
                """static void nv_drm_atomic_crtc_reset(struct drm_crtc *crtc)
{
    struct nv_drm_crtc_state *nv_state = nv_drm_crtc_state_alloc();

    if (!nv_state) {
        return;
    }

    drm_atomic_helper_crtc_reset(crtc);

    /*
     * The drm atomic helper function allocates a state object that is the wrong
     * size. Copy its contents into the one we allocated above and replace the
     * pointer.
     */
    if (crtc->state) {
        nv_state->base = *crtc->state;
        kfree(crtc->state);
        crtc->state = &nv_state->base;
    } else {
        kfree(nv_state);
    }
}""",
                """static struct drm_crtc_state *nv_drm_atomic_crtc_atomic_create_state(struct drm_crtc *crtc)
{
    struct nv_drm_crtc_state *nv_state = nv_drm_crtc_state_alloc();

    if (!nv_state) {
        return ERR_PTR(-ENOMEM);
    }

    __drm_atomic_helper_crtc_state_init(&nv_state->base, crtc);

    return &nv_state->base;
}""",
            ),
            (
                "    .reset                  = nv_drm_atomic_crtc_reset,",
                "    .atomic_create_state    = nv_drm_atomic_crtc_atomic_create_state,",
            ),
        ],
    )

    # 3. nvidia-drm/nvidia-drm-connector.c
    patch_file(
        root / "kernel-open/nvidia-drm/nvidia-drm-connector.c",
        [
            (
                "    .reset                  = drm_atomic_helper_connector_reset,",
                "    .atomic_create_state    = drm_atomic_helper_connector_create_state,",
            ),
        ],
    )

    # 4. nvidia-drm/nvidia-drm-drv.c
    patch_file(
        root / "kernel-open/nvidia-drm/nvidia-drm-drv.c",
        [
            (
                "#include <drm/drm_fb_helper.h>",
                "#include <drm/clients/drm_fbdev_helper.h>",
            ),
        ],
    )


if __name__ == "__main__":
    main()
