
class WorkspaceManager:

    SOURCE = "/testbed"

    WORKSPACE = "/workspace/repo"

    PYTHON = "/opt/miniconda3/envs/testbed/bin/python"

    def __init__(self, session):

        self.session = session

        self.prepared = False

        self.baseline_commit = None


    def prepare(self):

        if self.prepared:
            raise RuntimeError(
                "Workspace already prepared"
            )

        script = r"""
set -euo pipefail

umask 022

SOURCE=/testbed
TARGET=/workspace/repo

echo "--- Preparing Writable Workspace ---"

test -d "$SOURCE"
test -d /workspace
test ! -e "$TARGET"

mkdir "$TARGET"

cd "$SOURCE"

SOURCE_HEAD=$(git -c safe.directory=/testbed rev-parse HEAD)

SOURCE_TREE=$(git -c safe.directory=/testbed rev-parse 'HEAD^{tree}')

git -c safe.directory=/testbed diff --quiet HEAD --

echo "Source commit: $SOURCE_HEAD"
echo "Source tree: $SOURCE_TREE"

# Copy tracked files without copying Git history.

git -c safe.directory=/testbed ls-files -z \
    | tar -cf - --null --no-recursion -T - \
    | tar -xf - -C "$TARGET"

echo "Tracked source files copied."

# Create a fresh Git repository.

cd "$TARGET"

git init -q --template=

# Create Git exclusion directory and file.

mkdir -p .git/info

touch .git/info/exclude

git config user.name "Agent IQ"

git config user.email "agentiq@example.invalid"

git config core.autocrlf false

git config core.filemode true

git add -f -- .

TARGET_TREE=$(git write-tree)

echo "Workspace tree: $TARGET_TREE"

if [ "$SOURCE_TREE" != "$TARGET_TREE" ]; then

    echo "ERROR: Workspace source tree mismatch."

    exit 11

fi

echo "Source tree verification: PASSED"

git commit -q --no-gpg-sign -m "Agent IQ evaluation baseline"

# Copy installed Astropy native extensions.

cd "$SOURCE"

find astropy -type f -name '*.so' -print0 \
    | while IFS= read -r -d '' path; do

        if [ ! -e "$TARGET/$path" ]; then

            cp --parents -- "$path" "$TARGET/"

            printf '/%s\n' "$path" \
                >> "$TARGET/.git/info/exclude"

        fi

    done

# Preserve the generated Astropy version module
# when it is available in the source environment.
VERSION_FILE=astropy/_version.py

if [ -f "$SOURCE/$VERSION_FILE" ]; then

    if [ ! -e "$TARGET/$VERSION_FILE" ]; then

        cp -- "$SOURCE/$VERSION_FILE" \
            "$TARGET/$VERSION_FILE"

        printf '/%s\n' "$VERSION_FILE" \
            >> "$TARGET/.git/info/exclude"

        cmp -s "$SOURCE/$VERSION_FILE" \
            "$TARGET/$VERSION_FILE"

        echo "Generated Astropy version metadata prepared."

    fi

fi

cd "$TARGET"

echo "Native runtime extensions prepared."

test -z "$(git status --porcelain)"

test -z "$(git remote)"

echo "Workspace status: clean"

echo "Git history: $(git rev-list --count HEAD) commit"

echo "Workspace size:"

du -sh "$TARGET"

echo "BASELINE_COMMIT=$(git rev-parse HEAD)"

echo "WORKSPACE_PREPARATION_PASSED"
"""

        result = self.session.execute(
            [
                "/bin/bash",
                "-c",
                script
            ],
            workdir=self.SOURCE
        )

        print(result["output"].strip())

        if (
            result["exit_code"] != 0
            or "WORKSPACE_PREPARATION_PASSED"
            not in result["output"]
        ):
            raise RuntimeError(
                "Workspace preparation failed"
            )

        for line in result["output"].splitlines():

            if line.startswith("BASELINE_COMMIT="):

                self.baseline_commit = line.split(
                    "=", 1
                )[1]

        if not self.baseline_commit:

            raise RuntimeError(
                "Workspace baseline commit missing"
            )

        self.prepared = True

        return {
            "workspace": self.WORKSPACE,
            "baseline_commit": self.baseline_commit,
            "status": "prepared"
        }


    def execute(self, command):

        if not self.prepared:

            raise RuntimeError(
                "Prepare workspace before execution"
            )

        return self.session.execute(
            [
                "env",

                f"PYTHONPATH={self.WORKSPACE}",

                *command
            ],
            workdir=self.WORKSPACE
        )


    def get_status(self):

        result = self.execute([
            "git",
            "status",
            "--porcelain"
        ])

        if result["exit_code"] != 0:

            raise RuntimeError(
                "Could not retrieve workspace status"
            )

        return result["output"].strip()


    def get_diff(self):

        result = self.execute([
            "git",
            "diff",
            "--no-ext-diff",
            "--binary",
            self.baseline_commit,
            "--"
        ])

        if result["exit_code"] != 0:

            raise RuntimeError(
                "Could not retrieve workspace diff"
            )

        return result["output"]


    def get_baseline_commit(self):

        if not self.prepared:

            raise RuntimeError(
                "Workspace not prepared"
            )

        return self.baseline_commit
