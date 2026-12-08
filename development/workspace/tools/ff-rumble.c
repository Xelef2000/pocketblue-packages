// SPDX-License-Identifier: GPL-2.0-only
/* Minimal force-feedback rumble exerciser for bring-up testing. */

#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

int main(int argc, char **argv)
{
	struct ff_effect effect = {
		.type = FF_RUMBLE,
		.id = -1,
	};
	struct input_event event = {
		.type = EV_FF,
		.value = 1,
	};
	unsigned long magnitude = 0x2000;
	unsigned long duration_ms = 200;
	int fd;

	if (argc < 2 || argc > 4) {
		fprintf(stderr, "usage: %s DEVICE [MAGNITUDE] [DURATION_MS]\n",
			argv[0]);
		return 2;
	}

	if (argc >= 3)
		magnitude = strtoul(argv[2], NULL, 0);
	if (argc >= 4)
		duration_ms = strtoul(argv[3], NULL, 0);
	if (magnitude > 0xffff || duration_ms > 5000) {
		fprintf(stderr, "magnitude must be <= 65535 and duration <= 5000 ms\n");
		return 2;
	}

	fd = open(argv[1], O_RDWR);
	if (fd < 0) {
		fprintf(stderr, "open %s: %s\n", argv[1], strerror(errno));
		return 1;
	}

	effect.u.rumble.strong_magnitude = magnitude;
	effect.replay.length = duration_ms;
	if (ioctl(fd, EVIOCSFF, &effect) < 0) {
		fprintf(stderr, "EVIOCSFF: %s\n", strerror(errno));
		close(fd);
		return 1;
	}

	event.code = effect.id;
	if (write(fd, &event, sizeof(event)) != sizeof(event)) {
		fprintf(stderr, "start effect: %s\n", strerror(errno));
		close(fd);
		return 1;
	}

	usleep((duration_ms + 50) * 1000);
	event.value = 0;
	if (write(fd, &event, sizeof(event)) != sizeof(event)) {
		fprintf(stderr, "stop effect: %s\n", strerror(errno));
		close(fd);
		return 1;
	}

	ioctl(fd, EVIOCRMFF, effect.id);
	close(fd);
	return 0;
}
