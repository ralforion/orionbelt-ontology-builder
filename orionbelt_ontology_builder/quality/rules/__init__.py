# SPDX-FileCopyrightText: RALFORION d.o.o.
#
# SPDX-License-Identifier: BUSL-1.1

"""The rule modules. Importing this package registers every rule; the
registry keeps them in ID order."""

from . import metadata, naming, skos, structure  # noqa: F401
