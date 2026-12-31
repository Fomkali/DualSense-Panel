// One short double pulse. Never grab the input device or modify global gain.
#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

static int play(int fd, int dry_run) {
    struct input_id id;
    unsigned char ff[FF_MAX / 8 + 1] = {0};
    if (ioctl(fd, EVIOCGID, &id) < 0 ||
        ioctl(fd, EVIOCGBIT(EV_FF, sizeof(ff)), ff) < 0)
        return -1;
    if ((id.bustype != BUS_USB && id.bustype != BUS_BLUETOOTH) ||
        id.vendor != 0x054c || (id.product != 0x0ce6 && id.product != 0x0df2) ||
        !(ff[FF_RUMBLE / 8] & (1u << (FF_RUMBLE % 8)))) {
        errno = ENODEV;
        return -1;
    }
    if (dry_run)
        return 0;
    struct ff_effect effect = {
        .type = FF_RUMBLE, .id = -1, .replay.length = 145,
        .u.rumble = {.strong_magnitude = 0x9400, .weak_magnitude = 0x6400}
    };
    if (ioctl(fd, EVIOCSFF, &effect) < 0)
        return -1;
    const struct input_event start = {.type = EV_FF, .code = effect.id, .value = 1};
    for (int i = 0; i < 2; i++) {
        if (write(fd, &start, sizeof(start)) != (ssize_t)sizeof(start))
            return -1;
        usleep(i ? 195000 : 280000);
    }
    return ioctl(fd, EVIOCRMFF, effect.id);
}

int main(int argc, char **argv) {
    if ((argc != 2 && argc != 3) || (argc == 3 && strcmp(argv[2], "--check")))
        return 2;
    const char prefix[] = "/dev/input/event";
    size_t n = sizeof(prefix) - 1;
    if (strncmp(argv[1], prefix, n) || !argv[1][n] ||
        strspn(argv[1] + n, "0123456789") != strlen(argv[1] + n))
        return 2;
    int fd = open(argv[1], O_RDWR | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    int rc = fd == -1 ? -1 : play(fd, argc == 3);
    if (rc < 0)
        perror("DualSense rumble");
    if (fd >= 0)
        close(fd);
    return rc < 0;
}
