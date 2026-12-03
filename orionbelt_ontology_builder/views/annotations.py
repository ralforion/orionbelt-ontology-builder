# SPDX-FileCopyrightText: RALFORION d.o.o.
#
# SPDX-License-Identifier: BUSL-1.1

"""The annotations page."""

import contextlib

import streamlit as st

from .. import languages
from ..ui import (
    LANG_PACK_TAB_KEY,
    _cb_toggle_edit,
    _close_entity,
    _download_or_save,
    _is_open,
    _language_pack_picked,
    _uid,
    annotation_resource_options,
    clearable_selectbox,
    delete_custom_language_pack,
    flash_bulk_result,
    format_label_name,
    language_pack_entries,
    language_pack_names,
    option_sort_key,
    render_add_annotation,
    render_annotation_form,
    save_checkpoint,
    save_custom_language_pack,
    seed_language_pack_picker,
    set_active_language_pack,
    set_flash_message,
    show_message,
    sized_table,
)


def _rename_annotation_type(ont, ann_type, new_name):
    """Apply one annotation-type rename, reporting why it was refused (#287).

    Returns True when the graph changed; the caller reruns. The engine tells the
    two refusals apart: a name it cannot use at all raises, a name already taken
    comes back as False, and only the second is about this ontology's contents.
    """
    new_name = (new_name or "").strip()
    if not new_name:
        show_message("Annotation type name is required!", "error")
        return False
    try:
        renamed = ont.rename_annotation_property(ann_type["uri"], new_name)
    except ValueError as exc:
        show_message(str(exc), "error")
        return False
    if not renamed:
        show_message(f"Cannot rename: '{new_name}' is already in use!", "error")
        return False
    save_checkpoint("Rename annotation type")
    return True


def render_annotation_types(ont):
    """Render the "Annotation Types" tab.

    A separate function so it can be driven directly in tests, for the reason
    given on :func:`render_add_annotation`: the page's tab picker is a
    ``segmented_control``, which AppTest mis-serializes.
    """
    st.subheader("Annotation Types")
    st.caption(
        "The annotation types this ontology defines itself. Renaming one "
        "rewrites every annotation that uses it, so no values are lost. Types "
        "from another vocabulary (rdfs:label, skos:definition, an imported "
        "ontology's) are defined there, not here, and are not listed."
    )

    ann_types = ont.get_custom_annotation_properties()
    if not ann_types:
        st.info(
            "No custom annotation types yet. Add an annotation under "
            "'Add Annotation' with a type of your own to create one."
        )
        return

    for ann_type in ann_types:
        row_key = _uid(ann_type["uri"])
        col1, col2, col3 = st.columns([3, 3, 0.7])
        with col1:
            st.write(f"**{ann_type['display']}**")
        with col2:
            uses = ann_type["usage"]
            st.write(f"{uses} annotation{'' if uses == 1 else 's'}")
        with col3:
            st.button(
                "✏️",
                key=f"edit_anntype_{row_key}",
                help="Rename this annotation type",
                on_click=_cb_toggle_edit,
                args=("anntype", row_key),
            )

        if _is_open("anntype", row_key, "edit"):
            with st.form(f"rename_anntype_form_{row_key}"):
                new_name = st.text_input(
                    "Name",
                    value=ann_type["local_name"],
                    key=f"anntype_name_{row_key}",
                    help="A name keeps the type in its current namespace. A "
                    "bound prefix ('ex:note') or a full URI moves it.",
                )
                fcol1, fcol2 = st.columns(2)
                with fcol1:
                    submitted = st.form_submit_button(
                        "Rename", type="primary", use_container_width=True
                    )
                with fcol2:
                    cancelled = st.form_submit_button(
                        "Cancel", use_container_width=True
                    )

            if cancelled:
                _close_entity("anntype")
                st.rerun()
            if submitted and _rename_annotation_type(ont, ann_type, new_name):
                _close_entity("anntype")
                set_flash_message(
                    f"Annotation type renamed to '{new_name.strip()}'", "success"
                )
                st.rerun()


def custom_pack_names() -> list[str]:
    """Names already taken by a custom pack, for the two create paths."""
    return [n for n in language_pack_names() if n not in languages.BUILTIN_PACKS]


def _pack_rows_to_entries(frame) -> list[dict]:
    """The editor's rows as pack entries.

    ``fillna`` before anything else: a cell the user left alone comes back as
    NaN, and a NaN read as a string is the code ``nan`` — a valid language tag,
    which is exactly how it would have reached the graph unnoticed.
    """
    rows = frame.fillna("").astype(str).to_dict("records")
    return [
        {"code": r.get("Code", "").strip(), "label": r.get("Language", "").strip()}
        for r in rows
    ]


def render_language_packs():
    """Render the "Language Packs" tab (issue #252).

    Where packs are made, and — as of issue #293 — where one is chosen: the pack
    this tab shows is the pack the Language fields draw from, the same choice the
    sidebar picker carries between pages. Two controls for it rather than one
    because the fields are on three pages and in the graph panel, but the pack
    picked here holds for all of them, so a pack can be built and then used
    without hunting for a second switch.

    The built-in packs are read-only lists to copy from — they are the way back
    to a known set of codes, so nothing here can overwrite one.
    """
    import pandas as pd

    st.subheader("Language Packs")
    st.caption(
        "Which codes the Language fields offer. Two packs ship with the app; "
        "a pack of your own can be the short list of languages this ontology "
        "actually uses, or codes for a language no standard names. The pack "
        "picked here is the one in use, everywhere, and the sidebar shows it."
    )

    if st.session_state.pop("_lang_pack_clear_new_name", False):
        st.session_state["lang_pack_new_name"] = ""

    names = language_pack_names()
    # One choice, two pickers: seeded from the active pack before this one is
    # drawn, and pushing what it now shows back on change. That is also how the
    # create / import / delete paths re-point it — a widget's value cannot be
    # assigned once it has been instantiated, and they run below it.
    seed_language_pack_picker(LANG_PACK_TAB_KEY)
    viewing = st.selectbox(
        "Pack",
        names,
        key=LANG_PACK_TAB_KEY,
        on_change=_language_pack_picked,
        args=(LANG_PACK_TAB_KEY,),
        help="The pack every Language field offers its codes from.",
    )
    entries = language_pack_entries(viewing)
    frame = pd.DataFrame(
        [{"Code": e["code"], "Language": e["label"]} for e in entries],
        columns=["Code", "Language"],
    )
    is_builtin = viewing in languages.BUILTIN_PACKS
    # Keyed by pack: one editor key across packs would carry the rows you typed
    # into one pack over into the next one you looked at.
    pack_key = _uid(viewing)

    if is_builtin:
        st.caption(
            f"{len(entries)} codes. Built-in packs can't be edited — copy one "
            "below to make a version of your own."
        )
        with sized_table():
            st.dataframe(frame, hide_index=True, width="stretch")
    else:
        with sized_table():
            edited = st.data_editor(
                frame,
                num_rows="dynamic",
                hide_index=True,
                column_config={
                    "Code": st.column_config.TextColumn(
                        "Code",
                        help="The tag written into the ontology: letters, "
                        "optionally '-' and more letters or digits. For a language "
                        "no standard names, use 'x-yourcode' or one of "
                        "'qaa'–'qtz'.",
                        required=True,
                    ),
                    "Language": st.column_config.TextColumn(
                        "Language", help="Shown beside the code, e.g. 'Old Norse'."
                    ),
                },
                key=f"lang_pack_rows_{pack_key}",
                width="stretch",
            )
        save_col, del_col = st.columns(2)
        with save_col:
            if st.button(
                "Save pack",
                type="primary",
                use_container_width=True,
                key=f"lang_pack_save_{pack_key}",
            ):
                reason = save_custom_language_pack(
                    viewing, _pack_rows_to_entries(edited)
                )
                if reason:
                    show_message(reason, "error")
                else:
                    set_flash_message(f"Pack '{viewing}' saved!", "success")
                    st.rerun()
        with del_col:
            if st.button(
                "Delete pack",
                use_container_width=True,
                key=f"lang_pack_del_{pack_key}",
            ):
                st.session_state["_lang_pack_confirm_delete"] = viewing
        if st.session_state.get("_lang_pack_confirm_delete") == viewing:
            st.warning(
                f"Delete '{viewing}'? Annotations already tagged with its codes "
                "keep them; only the list goes."
            )
            yes_col, no_col = st.columns(2)
            with yes_col:
                if st.button(
                    "Confirm delete",
                    type="primary",
                    use_container_width=True,
                    key=f"lang_pack_del_yes_{pack_key}",
                ):
                    delete_custom_language_pack(viewing)
                    st.session_state.pop("_lang_pack_confirm_delete", None)
                    # The pack it was in use as has gone: fall back rather than
                    # leave every Language field pointed at a name nothing
                    # answers to.
                    set_active_language_pack(languages.DEFAULT_PACK)
                    set_flash_message(f"Pack '{viewing}' deleted.", "success")
                    st.rerun()
            with no_col:
                if st.button(
                    "Cancel",
                    use_container_width=True,
                    key=f"lang_pack_del_no_{pack_key}",
                ):
                    st.session_state.pop("_lang_pack_confirm_delete", None)
                    st.rerun()

    _download_or_save(
        "Download pack",
        languages.pack_to_json(viewing, entries),
        f"{viewing.replace(' ', '_')}.json",
        mime="application/json",
        key=f"lang_pack_{pack_key}",
    )

    st.divider()
    st.markdown("**New pack**")
    new_col, from_col = st.columns([2, 2])
    with new_col:
        new_name = st.text_input(
            "Name", key="lang_pack_new_name", placeholder="Project codes"
        )
    with from_col:
        start_from = st.selectbox(
            "Start from",
            ["Empty", *names],
            key="lang_pack_new_from",
            help="Copy an existing pack's codes into the new one, then trim it.",
        )
    if st.button("Create pack", key="lang_pack_create"):
        seed = [] if start_from == "Empty" else language_pack_entries(start_from)
        if new_name.strip() in custom_pack_names():
            show_message(f"'{new_name.strip()}' already exists.", "error")
        elif reason := save_custom_language_pack(new_name, seed):
            show_message(reason, "error")
        else:
            # Put the new pack in use, so the editor below is its rows rather
            # than the pack it was copied from, and the Language fields offer
            # what was just made without a second switch to find.
            set_active_language_pack(new_name.strip())
            st.session_state["_lang_pack_clear_new_name"] = True
            set_flash_message(f"Pack '{new_name.strip()}' created!", "success")
            st.rerun()

    st.divider()
    st.markdown("**Import a pack**")
    uploaded = st.file_uploader(
        "Pack file (.json)", type=["json"], key="lang_pack_upload"
    )
    import_name = st.text_input(
        "Name it",
        key="lang_pack_import_name",
        help="Leave empty to use the name inside the file.",
    )
    if uploaded is not None and st.button("Import pack", key="lang_pack_import"):
        try:
            file_name, file_entries = languages.pack_from_json(
                uploaded.getvalue().decode("utf-8")
            )
        except (ValueError, UnicodeDecodeError) as exc:
            show_message(str(exc), "error")
            return
        # Both halves arrive stripped, which the checks below rely on: a pack
        # saves under its trimmed name, so a padded one would miss the
        # duplicate check and then name no pack to put in use.
        target = import_name.strip() or file_name
        if not target:
            show_message("The file has no name in it — name it above.", "error")
        elif target in custom_pack_names():
            show_message(f"'{target}' already exists. Name it something else.", "error")
        elif reason := save_custom_language_pack(target, file_entries):
            show_message(reason, "error")
        else:
            set_active_language_pack(target)
            set_flash_message(
                f"Pack '{target}' imported ({len(file_entries)} codes).", "success"
            )
            st.rerun()


def bulk_annotation_updates(frame, uris_by_name):
    """The Bulk Edit rows as engine updates, plus the names it could not resolve.

    Rows are labelled with the resource's local name, which is what a
    spreadsheet can be read and typed in, but they are applied by URI: a local
    name resolves into this ontology's namespace, so a row about an imported
    resource used to annotate a namesake that does not exist. A name that more
    than one resource answers to is returned as ambiguous rather than guessed
    at, and a name nothing answers to is passed through as typed, so a row
    written by hand still behaves as it did.

    ``fillna`` first, for the reason :func:`_pack_rows_to_entries` gives: a cell
    the user never touched arrives as NaN, and the engine strips the language
    tag before its per-row guard, so one such cell used to abort the whole batch
    with an AttributeError.

    Split out of the page so it can be tested directly: the tab picker is a
    ``segmented_control``, which AppTest mis-serializes.
    """
    updates: list[dict] = []
    ambiguous: list[str] = []
    for row in frame.fillna("").astype(str).to_dict("records"):
        action = row.get("Action", "keep")
        if action not in ("add", "delete"):
            continue
        named = row.get("Resource", "").strip()
        known = uris_by_name.get(named, set())
        if len(known) > 1:
            # Two namespaces, one local name: which one the row means cannot be
            # read off it, and either guess writes to the wrong resource.
            ambiguous.append(named)
            continue
        updates.append(
            {
                "resource": next(iter(known), named),
                "predicate": row.get("Predicate", ""),
                "value": row.get("Value", ""),
                "lang": row.get("Language", ""),
                "action": action,
            }
        )
    return updates, ambiguous


#: Above this many resources the Bulk Edit table is built only for the ones a
#: filter names. Building it reads every resource's annotations, and the grid
#: sends every row to the browser: at 65k resources that was 2 s on every
#: rerun and 118k rows.
BULK_EDIT_MAX_RESOURCES = 2_000


#: Up to this many rows the Bulk Edit grid is as tall as its rows, which
#: leaves Apply Changes in view in any usual window. A longer grid fills the
#: window down to just above the button instead, and scrolls inside: the
#: browser knows the window's height and Python does not, so that is CSS
#: (``.st-key-bulk_edit_grid`` in ``ui._CUSTOM_CSS``) with the grid set to
#: ``height="stretch"``. Streamlit's default, a fixed ten-row box, left a
#: large window mostly empty; a fixed twenty rows pushed the button out of a
#: small one.
BULK_EDIT_FIT_ROWS = 10

#: Pixel height of a grid row and of its header, in Streamlit's data editor.
_GRID_ROW_PX = 35


def _bulk_edit_height(rows: int) -> int:
    """A short grid's height: its rows, plus the header and the row for
    adding one, and the border."""
    return _GRID_ROW_PX * (rows + 2) + 3


def _bulk_edit_resources(all_resources: list[dict]) -> list[dict]:
    """The resources whose annotations the Bulk Edit table shows.

    All of them up to :data:`BULK_EDIT_MAX_RESOURCES`. Past that, the ones
    whose name or label contains what the filter holds, at most that many;
    none until something is typed. Rows only ever act when marked ``add`` or
    ``delete``, so editing part of the annotations leaves the rest alone, and
    a row added by hand may still name any resource.
    """
    if len(all_resources) <= BULK_EDIT_MAX_RESOURCES:
        return all_resources
    needle = st.text_input(
        "Resources whose name or label contains",
        key="bulk_annotations_filter",
        help=f"{len(all_resources):,} resources are too many to edit at once. "
        "The table shows the annotations of the ones that match.",
    )
    query = needle.strip().lower()
    if not query:
        st.info(
            f"{len(all_resources):,} resources. Type part of a name or label to "
            "edit their annotations, or add rows for any resource below."
        )
        return []
    matches = [
        res
        for res in all_resources
        if query in res["name"].lower() or query in (res.get("label") or "").lower()
    ]
    if len(matches) > BULK_EDIT_MAX_RESOURCES:
        st.caption(
            f"{len(matches):,} resources match; the first "
            f"{BULK_EDIT_MAX_RESOURCES:,} are shown. Narrow the filter to reach "
            "the rest."
        )
        return matches[:BULK_EDIT_MAX_RESOURCES]
    return matches


def _render_stray_annotation_repair(ont, resource_uri, resource_name):
    """Offer to move annotations an older version put on the wrong subject.

    Adding an annotation used to address the resource by local name, which
    resolves into this ontology's namespace — so anything annotated on an
    imported class landed on a namesake nothing declares. Reading by URI now
    means those annotations are no longer listed here, which would leave them
    invisible as well as unreachable, so where one exists it is named and can be
    moved onto the resource it was meant for.
    """
    stray = ont.stray_annotation_subject(resource_uri)
    if not stray:
        return
    count = len(ont.get_annotations(stray))
    one = count == 1
    st.warning(
        f"{count} annotation{'' if one else 's'} for '{resource_name}' "
        f"{'sits' if one else 'sit'} on `{stray}`, where an earlier version of "
        f"this app wrote {'it' if one else 'them'}. Nothing here can edit or "
        f"delete {'it' if one else 'them'} while "
        f"{'it is' if one else 'they are'} there."
    )
    if st.button(
        f"Move {'it' if one else 'them'} onto {resource_name}",
        key=f"adopt_ann_{_uid(resource_uri)}",
        type="primary",
    ):
        moved = ont.adopt_stray_annotations(resource_uri)
        save_checkpoint("Move misplaced annotations")
        set_flash_message(
            f"Moved {moved} annotation{'' if moved == 1 else 's'} "
            f"onto '{resource_name}'.",
            "success",
        )
        st.rerun()


def render_view_annotations(
    ont, all_resources, classes, object_props, data_props, individuals
):
    """Render the "View Annotations" tab.

    A separate function so it can be driven directly in tests, for the reason
    given on :func:`render_add_annotation`: the page's tab picker is a
    ``segmented_control``, which AppTest mis-serializes, so a row's buttons
    cannot be clicked from a page run.
    """
    if not all_resources:
        st.info(
            "No resources to annotate. Create classes, properties, or individuals first."
        )
    else:
        # Filter by resource type
        col1, col2 = st.columns([1, 3])
        with col1:
            filter_types = ["All"] + list({r["type"] for r in all_resources})
            selected_type = st.selectbox(
                "Filter by Type", options=filter_types, key="filter_type"
            )

        # Filter resources based on selection
        if selected_type == "All":
            filtered_resources = all_resources
        else:
            filtered_resources = [
                r for r in all_resources if r["type"] == selected_type
            ]

        _view_opts, _view_lookup = annotation_resource_options(filtered_resources)
        with col2:
            if filtered_resources:
                selected = clearable_selectbox(
                    "Select Resource",
                    _view_opts,
                    key="view_annotations_select",
                    current_display=_view_opts[0] if _view_opts else None,
                )
            else:
                selected = None
                st.info(f"No {selected_type} resources found.")

        if selected:
            # The option the picker holds, not the first resource that renders
            # the same way: two of the same local name used to share an option,
            # so the namesake's annotations could not be reached from here.
            resource = _view_lookup.get(selected)
            if resource:
                resource_name = resource["name"]
                # By URI, as the editor below already addresses it: read by
                # local name, an imported resource's annotations were looked
                # for in this ontology's namespace instead of its own.
                resource_uri = resource.get("uri") or resource_name
                annotations = ont.get_annotations(resource_uri)
                _render_stray_annotation_repair(ont, resource_uri, resource_name)

                if not annotations:
                    st.info(f"No annotations found for '{resource_name}'")
                else:
                    st.subheader(f"Annotations for {selected}")
                    for _ai, ann in enumerate(annotations):
                        # By position, the way the restriction rows are
                        # keyed: a resource can carry two annotations that
                        # differ only in language, and they would otherwise
                        # share a key and open each other's editor.
                        row_key = f"{_uid(resource_uri)}_{_ai}"
                        col1, col2, col3, col4 = st.columns([2, 4, 0.7, 0.7])
                        with col1:
                            # Show prefixed predicate (e.g., rdfs:label, skos:prefLabel)
                            predicate_display = ann.get(
                                "predicate_prefixed", ann["predicate"]
                            )
                            st.write(f"**{predicate_display}**")
                        with col2:
                            lang_str = (
                                f" @{ann['language']}" if ann.get("language") else ""
                            )
                            dtype_str = (
                                f" ({ann['datatype']})" if ann.get("datatype") else ""
                            )
                            st.write(f"{ann['value']}{lang_str}{dtype_str}")
                        with col3:
                            st.button(
                                "✏️",
                                key=f"edit_ann_{row_key}",
                                help="Edit this annotation",
                                on_click=_cb_toggle_edit,
                                args=("ann", row_key),
                            )
                        with col4:
                            if st.button(
                                "🗑️",
                                key=f"del_ann_{row_key}",
                                help="Delete this annotation",
                            ):
                                ont.delete_annotation(
                                    resource_uri,
                                    ann.get("predicate_uri", ann["predicate"]),
                                    ann["value"],
                                    lang=ann.get("language"),
                                    # Full URI, and the resource/literal
                                    # distinction: passing the display local
                                    # name or treating an IRI object as a
                                    # literal deletes nothing while
                                    # reporting success (issue #223 review).
                                    datatype=ann.get("datatype_uri")
                                    or ann.get("datatype"),
                                    value_is_uri=bool(ann.get("is_uri")),
                                )
                                save_checkpoint("Delete annotation")
                                set_flash_message("Annotation deleted!", "success")
                                st.rerun()

                        if _is_open("ann", row_key, "edit"):
                            render_annotation_form(
                                ont,
                                resource_uri,
                                ann,
                                row_key,
                                classes,
                                object_props,
                                data_props,
                                individuals,
                                on_close=lambda: _close_entity("ann"),
                            )


def render_annotations():
    """Render the annotations management page."""
    st.header("Annotations")

    ont = st.session_state.ontology
    classes = ont.get_classes()
    object_props = ont.get_object_properties()
    data_props = ont.get_data_properties()
    individuals = ont.get_individuals()

    # Combine all resources with their labels
    all_resources = []
    for c in classes:
        display = format_label_name(c["name"], c.get("label"))
        all_resources.append(
            {
                "name": c["name"],
                "uri": c["uri"],
                "label": c.get("label"),
                "type": "Class",
                "display": display,
            }
        )
    for p in object_props:
        display = format_label_name(p["name"], p.get("label"))
        all_resources.append(
            {
                "name": p["name"],
                "uri": p["uri"],
                "label": p.get("label"),
                "type": "Object Property",
                "display": display,
            }
        )
    for p in data_props:
        display = format_label_name(p["name"], p.get("label"))
        all_resources.append(
            {
                "name": p["name"],
                "uri": p["uri"],
                "label": p.get("label"),
                "type": "Data Property",
                "display": display,
            }
        )
    for i in individuals:
        display = format_label_name(i["name"], i.get("label"))
        all_resources.append(
            {
                "name": i["name"],
                "uri": i["uri"],
                "label": i.get("label"),
                "type": "Individual",
                "display": display,
            }
        )

    # Sort all resources by display text
    all_resources.sort(key=lambda r: option_sort_key(r["display"]))

    _ann_tab = st.segmented_control(
        "Section",
        [
            "View Annotations",
            "Add Annotation",
            "Annotation Types",
            "Language Packs",
            "Bulk Edit",
        ],
        default="View Annotations",
        key="ann_active_tab",
        label_visibility="collapsed",
    )
    if not _ann_tab:
        _ann_tab = "View Annotations"

    if _ann_tab == "View Annotations":
        render_view_annotations(
            ont, all_resources, classes, object_props, data_props, individuals
        )

    if _ann_tab == "Add Annotation":
        render_add_annotation(ont, all_resources)

    if _ann_tab == "Annotation Types":
        render_annotation_types(ont)

    if _ann_tab == "Language Packs":
        render_language_packs()

    if _ann_tab == "Bulk Edit":
        st.subheader("Bulk Edit Annotations")
        st.caption(
            "Edit annotations in a spreadsheet. Add rows to create, mark action as 'delete' to remove."
        )

        # Which URIs each local name answers to, for bulk_annotation_updates.
        uris_by_name: dict[str, set[str]] = {}
        for res in all_resources:
            uris_by_name.setdefault(res["name"], set()).add(
                res.get("uri") or res["name"]
            )

        # Build initial data from existing annotations
        annotation_data = []
        for res in _bulk_edit_resources(all_resources):
            annots = ont.get_annotations(res.get("uri") or res["name"])
            for a in annots:
                annotation_data.append(
                    {
                        "Resource": res["name"],
                        "Predicate": a.get(
                            "predicate_prefixed", a.get("predicate", "")
                        ),
                        "Value": a.get("value", ""),
                        "Language": a.get("language", ""),
                        "Action": "keep",
                    }
                )

        import pandas as pd

        if annotation_data:
            df = pd.DataFrame(annotation_data)
        else:
            df = pd.DataFrame(
                columns=["Resource", "Predicate", "Value", "Language", "Action"]
            )

        # A long grid goes in a box the CSS sizes to the window (see
        # BULK_EDIT_FIT_ROWS); the filter above it, when shown, takes room.
        filtered = len(all_resources) > BULK_EDIT_MAX_RESOURCES
        long_grid = len(df) > BULK_EDIT_FIT_ROWS
        box_key = "bulk_edit_grid_filtered" if filtered else "bulk_edit_grid"
        with (
            sized_table(),
            st.container(key=box_key) if long_grid else contextlib.nullcontext(),
        ):
            edited_df = st.data_editor(
                df,
                num_rows="dynamic",
                column_config={
                    "Action": st.column_config.SelectboxColumn(
                        "Action",
                        options=["keep", "add", "delete"],
                        default="add",
                    ),
                },
                key="bulk_annotations_editor",
                height="stretch" if long_grid else _bulk_edit_height(len(df)),
                width="stretch",
            )

        if st.button("Apply Changes", type="primary", key="bulk_apply_annotations"):
            updates, ambiguous = bulk_annotation_updates(edited_df, uris_by_name)
            if updates or ambiguous:
                result = ont.bulk_update_annotations(updates) if updates else None
                applied = result["applied"] if result else 0
                errors = list(result["errors"]) if result else []
                errors += [
                    {
                        "resource": name,
                        "error": f"'{name}' names more than one resource. "
                        "Use its full URI in this column.",
                    }
                    for name in ambiguous
                ]
                if applied:
                    save_checkpoint("Bulk edit annotations")
                msg = f"Applied {applied} change(s)"
                if errors:
                    msg += f", {len(errors)} error(s): {errors[0]['error']}"
                # Flash (not show_message) so the summary survives the rerun below.
                flash_bulk_result(msg, "warning" if errors else "success")
                st.rerun()
            else:
                show_message(
                    "No changes to apply. Set Action to 'add' or 'delete'.", "info"
                )
