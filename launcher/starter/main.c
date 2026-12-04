/* Main executable of Fruit Slash.app.
 *
 * macOS decides camera access for the "responsible" app of a process. If the
 * app's main executable were the shell script itself, that would be
 * /bin/bash, which macOS never asks about, and the request would land on
 * whatever Python happens to be running instead (python.org's Python is
 * never allowed the camera). This small program stays running as the app, so
 * everything it starts asks for the camera as "Fruit Slash".
 *
 * Build: launcher/starter/build.sh
 */
#include <limits.h>
#include <mach-o/dyld.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>

extern char **environ;

int main(int argc, char *argv[]) {
    char exe[PATH_MAX], real[PATH_MAX], script[PATH_MAX];
    uint32_t size = sizeof(exe);
    if (_NSGetExecutablePath(exe, &size) != 0 || realpath(exe, real) == NULL)
        return 1;
    /* real = .../Fruit Slash.app/Contents/MacOS/FruitSlash */
    for (int i = 0; i < 2; i++) {
        char *slash = strrchr(real, '/');
        if (slash == NULL) return 1;
        *slash = '\0';
    }
    snprintf(script, sizeof(script), "%s/Resources/FruitSlash.sh", real);

    char **args = calloc((size_t)argc + 2, sizeof(char *));
    if (args == NULL) return 1;
    args[0] = "/bin/bash";
    args[1] = script;
    for (int i = 1; i < argc; i++)
        args[i + 1] = argv[i];

    pid_t pid;
    if (posix_spawn(&pid, "/bin/bash", NULL, NULL, args, environ) != 0)
        return 1;
    int status;
    while (waitpid(pid, &status, 0) < 0) {}
    return WIFEXITED(status) ? WEXITSTATUS(status) : 1;
}
