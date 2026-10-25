#!/bin/sh
# Builds the RPM into build/rpmbuild and copies it to dist/.
# rpmbuild's helper scripts break on paths containing spaces, so it is pointed
# at a space-free symlink; the real output still lands inside this project.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
LINK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/resume-copier-rpm.XXXXXX")"
trap 'rm -rf "$LINK_DIR"' EXIT
mkdir -p "$DIR/build/rpmbuild/BUILD" "$DIR/build/rpmbuild/RPMS" "$DIR/build/rpmbuild/SOURCES" \
         "$DIR/build/rpmbuild/SPECS" "$DIR/build/rpmbuild/SRPMS" "$DIR/dist"
ln -s "$DIR/build/rpmbuild" "$LINK_DIR/topdir"
find "$DIR/src" -name __pycache__ -prune -exec rm -rf {} +
rpmbuild --define "_topdir $LINK_DIR/topdir" \
         --define "srcdir $DIR/src" \
         --define "packagingdir $DIR/packaging" \
         -bb "$DIR/packaging/resume-copier.spec"
cp "$DIR"/build/rpmbuild/RPMS/noarch/resume-copier-*.rpm "$DIR/dist/"
echo "Built: $(ls -1 "$DIR"/dist/resume-copier-*.rpm | tail -1)"
