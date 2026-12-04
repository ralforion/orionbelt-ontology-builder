# SPDX-FileCopyrightText: RALFORION d.o.o.
#
# SPDX-License-Identifier: BUSL-1.1

"""The BUSL parameter block must not go stale.

The Licensed Work used to name a version ("OrionBelt Ontology Builder 0.8"),
which nothing bumped, so the licence named a release from long before the code
it shipped with. It covers every version now, and the Change Date counts from
each version's own release, so no release has a date to edit either.
"""

import re
from pathlib import Path

_LICENSE = Path(__file__).resolve().parent.parent / "LICENSE"


def test_the_licensed_work_is_not_pinned_to_a_version():
    """A version here is a number no release bumps. Name the work, not a build."""
    text = _LICENSE.read_text()
    assert "Licensed Work:        OrionBelt Ontology Builder, all versions" in text
    assert not re.search(r"OrionBelt Ontology Builder,? v?\d", text)


def test_the_copyright_runs_from_the_first_year():
    """A range, so a later year is added rather than replacing 2025."""
    assert re.search(
        r"The Licensed Work is \(c\) 2025-20\d\d RALFORION d\.o\.o\.",
        _LICENSE.read_text(),
    )


def test_each_version_converts_four_years_after_its_release():
    """A fixed date converted every version on the same day, so a release made
    shortly before it was open after a few months. Four years is the longest
    the Business Source License allows."""
    text = _LICENSE.read_text()
    assert (
        "Change Date:          Four years from the date the Licensed Work version\n"
        "                      is first publicly released.\n"
    ) in text
    assert "Change License:       Apache License, Version 2.0" in text


def test_the_readme_promises_what_the_licence_says():
    """The README is what most people read. Versions up to 1.34.0 were released
    under the fixed 2030-03-30, and keep it as their latest date."""
    readme = (_LICENSE.parent / "README.md").read_text(encoding="utf-8")
    assert (
        "Each version converts to the Apache License 2.0 four years after its "
        "first public release; versions up to 1.34.0, released with a fixed "
        "Change Date, convert on 2030-03-30 at the latest."
    ) in readme
    assert "will convert to Apache License 2.0 on" not in readme


def test_the_grant_says_when_a_commercial_license_is_needed():
    """It said only that OrionBelt may not be embedded in a commercial product
    or service, which left both words open. It now defines a Commercial
    Offering and what is not one, and it limits the production-use grant
    rather than the rights the licence itself grants, as the BUSL's covenants
    require."""
    text = _LICENSE.read_text()
    assert (
        "Additional Use Grant: You may make production use of the Licensed Work,\n"
        "                      provided Your use does not include offering,\n"
    ) in text
    assert (
        '                      A "Commercial Offering" is a product or service\n'
        in text
    )
    assert "                      These are not Commercial Offerings:\n" in text
    assert "PROVIDED THAT you may" not in text
    readme = (_LICENSE.parent / "README.md").read_text(encoding="utf-8")
    assert (
        "Using it in production as part of a commercial product or service for "
        "others, including running it behind the scenes, requires a commercial "
        "license from RALFORION."
    ) in readme


def test_only_production_use_needs_the_commercial_license():
    """A Commercial Offering also covers products that ship copies. Saying
    that the offering needs a license read as restricting redistribution, which
    the BUSL grants unconditionally and Covenant 2 forbids an Additional Use
    Grant to narrow. The requirement is on production use."""
    text = _LICENSE.read_text()
    assert (
        "                      Production use of the Licensed Work as part of a\n"
        "                      Commercial Offering requires a commercial license\n"
    ) in text
    assert "A Commercial Offering requires" not in text


def test_running_it_for_customers_is_not_a_deliverable():
    """A paid endpoint that runs the builder and returns the generated files
    delivers only files, so the deliverables exception alone would have covered
    it. The exception holds only while the recipients do not use the Licensed
    Work themselves, as the professional-services exception already said."""
    text = _LICENSE.read_text()
    assert (
        "                          Work is not part of the delivery, the\n"
        "                          recipients do not use it themselves, for\n"
        "                          example by submitting requests or input for\n"
        "                          it to process, and the delivery is not made\n"
    ) in text


def test_a_service_that_pushes_its_output_is_not_a_deliverable():
    """A subscription that runs the builder on a schedule and sends its
    customers the files sends no requests to it and hands over only output, so
    the first two conditions of the deliverables exception left it free,
    although the grant counts a service delivered by running the Licensed Work
    as a Commercial Offering. A one-off deliverable stays free."""
    text = _LICENSE.read_text()
    assert (
        "                          it to process, and the delivery is not made\n"
        "                          as part of an ongoing service, such as a\n"
        "                          subscription, data feed or API, that runs\n"
        "                          the Licensed Work to produce it;\n"
    ) in text
    readme = (_LICENSE.parent / "README.md").read_text(encoding="utf-8")
    assert (
        "and the delivery is not made as part of an ongoing service, such as a "
        "subscription, data feed or API, that runs the Ontology Builder to "
        "produce it."
    ) in readme


def test_the_reuse_copy_is_the_licence():
    """REUSE wants the text under LICENSES/. It is the filled-in LICENSE, not
    SPDX's blank BUSL-1.1, which has no Parameters block and so no terms."""
    copy = _LICENSE.parent / "LICENSES" / "BUSL-1.1.txt"
    assert copy.read_bytes() == _LICENSE.read_bytes(), (
        "LICENSES/BUSL-1.1.txt differs from LICENSE; copy LICENSE over it"
    )
