#!/bin/bash

set -euo pipefail

umask 022

SOURCE=/testbed

EXPECTED_HEAD=d350420dae50c80ca33b845734c31428d62af0a8

EXPECTED_TREE=507f65ecab7408b900788d937fdad20e5b4e87b8

echo "AGENT IQ - AGENT IMAGE SANITIZATION"

# Prevent inherited Git settings from redirecting
# repository operations.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
unset GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES
unset GIT_COMMON_DIR

export GIT_CONFIG_NOSYSTEM=1
export GIT_CONFIG_GLOBAL=/dev/null
export GIT_TERMINAL_PROMPT=0

test -d "$SOURCE"
test ! -L "$SOURCE"
test -d "$SOURCE/.git"

cd "$SOURCE"

SOURCE_HEAD=$(git -c safe.directory=/testbed rev-parse HEAD)

SOURCE_TREE=$(git -c safe.directory=/testbed rev-parse 'HEAD^{tree}')

test "$SOURCE_HEAD" = "$EXPECTED_HEAD"

test "$SOURCE_TREE" = "$EXPECTED_TREE"

git -c safe.directory=/testbed diff --quiet HEAD --

echo "Original source commit verification: PASSED"

echo "Original source tree: $SOURCE_TREE"

# Create a temporary clean source directory.
CLEAN=$(mktemp -d /tmp/agentiq-source.XXXXXX)

# Copy tracked source files only.
git -c safe.directory=/testbed ls-files -z \
    | tar -cf - --null --no-recursion -T - \
    | tar -xf - -C "$CLEAN"

echo "Tracked source snapshot created."

# Initialize a fresh Git repository.
cd "$CLEAN"

git init -q --template=

mkdir -p .git/info

touch .git/info/exclude

git config user.name "Agent IQ"

git config user.email "agentiq@example.invalid"

git config core.autocrlf false

git config core.filemode true

git add -f -- .

NEW_TREE=$(git write-tree)

if [ "$NEW_TREE" != "$SOURCE_TREE" ]; then

    echo "ERROR: Clean source tree mismatch."

    exit 10

fi

echo "Clean source tree verification: PASSED"

# Create a reproducible synthetic baseline commit.
export GIT_AUTHOR_DATE="2000-01-01T00:00:00+00:00"

export GIT_COMMITTER_DATE="2000-01-01T00:00:00+00:00"

git commit -q --no-gpg-sign \
    -m "Agent IQ clean source baseline"

# Preserve Astropy native runtime extensions.
cd "$SOURCE"

find astropy -type f -name '*.so' -print0 \
    | while IFS= read -r -d '' path; do

        if [ ! -e "$CLEAN/$path" ]; then

            cp --parents -- "$path" "$CLEAN/"

            printf '/%s\n' "$path" \
                >> "$CLEAN/.git/info/exclude"

        fi

    done

echo "Native runtime extensions preserved."

# Preserve the generated Astropy version module.
VERSION_FILE=astropy/_version.py

test -f "$SOURCE/$VERSION_FILE"

test ! -L "$SOURCE/$VERSION_FILE"

test ! -e "$CLEAN/$VERSION_FILE"

cp -- "$SOURCE/$VERSION_FILE" "$CLEAN/$VERSION_FILE"

# Ignore generated runtime metadata in the new
# Git repository so the tracked source tree is unchanged.
printf '/%s\n' "$VERSION_FILE" \
    >> "$CLEAN/.git/info/exclude"

# Verify the copied metadata is identical.
cmp -s "$SOURCE/$VERSION_FILE" "$CLEAN/$VERSION_FILE"

echo "Generated Astropy version metadata: PRESERVED"





# Validate the new repository before replacing
# the source directory in the derived image.
cd "$CLEAN"

test "$(git rev-list --all --count)" = "1"

test -z "$(git remote)"

test -z "$(git status --porcelain)"

test ! -e .git/objects/info/alternates

if git cat-file -e "$EXPECTED_HEAD^{commit}" 2>/dev/null; then

    echo "ERROR: Original commit remains accessible."

    exit 11

fi

echo "Original Git history exclusion: PASSED"

echo "New Git history count: $(git rev-list --all --count)"

echo "New baseline commit: $(git rev-parse HEAD)"

# Make the clean repository readable by the
# existing non-root sandbox user.
chmod 0755 "$CLEAN"

# Replace /testbed in the derived image only.
cd /

rm -rf -- "$SOURCE"

mv -- "$CLEAN" "$SOURCE"

echo "AGENT_IMAGE_SANITIZATION_PASSED"