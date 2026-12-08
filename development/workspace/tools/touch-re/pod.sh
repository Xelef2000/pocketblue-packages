#!/usr/bin/env bash
set -euo pipefail
project_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
pod_name=duo2-touch-re
container_name=duo2-touch-re-tools
image_name=localhost/duo2-touch-re:ubuntu24.04
results_dir="$project_root/artifacts/touch-re-work"

case "${1:-help}" in
  build)
    podman build -t "$image_name" "$project_root/tools/touch-re"
    ;;
  start)
    mkdir -p "$results_dir"
    if ! podman pod exists "$pod_name"; then
      podman pod create --name "$pod_name" --userns=keep-id --network=none
    fi
    if ! podman container exists "$container_name"; then
      # Avoid recursively relabeling the large shared project on SELinux hosts.
      # Only the results directory is writable; no devices or host sockets mount.
      podman run -d --pod "$pod_name" --name "$container_name" \
        --security-opt label=disable --security-opt no-new-privileges \
        --cap-drop=all \
        -v "$project_root:/workspace:ro" \
        -v "$results_dir:/results:rw" "$image_name"
    else
      podman pod start "$pod_name"
    fi
    ;;
  exec)
    shift
    podman exec -i "$container_name" "$@"
    ;;
  shell)
    podman exec -it "$container_name" bash
    ;;
  stop)
    podman pod stop "$pod_name"
    ;;
  status)
    podman pod ps --filter "name=$pod_name"
    podman ps -a --filter "name=$container_name"
    ;;
  *)
    echo 'Usage: tools/touch-re/pod.sh {build|start|exec COMMAND...|shell|stop|status}'
    echo 'Rootless pod: duo2-touch-re; container: duo2-touch-re-tools'
    echo 'Project: /workspace (read-only); artifacts/touch-re-work: /results (writable)'
    echo 'The analysis pod has no network. Image builds use normal build networking.'
    echo 'Installed package versions: /opt/touch-re-packages.tsv'
    ;;
esac
