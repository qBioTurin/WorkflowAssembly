#!/bin/bash
#SBATCH --partition=broadwell-booked
#SBATCH -N 1 
#SBATCH --output=job_%j.out
#SBATCH --error=job_%j.err 
#SBATCH --reservation=assembly
# Keep the tool's status on the shared filesystem: ADW can return zero even
# when the command inside the container failed.
command_file=$(mktemp "$PWD/.wtdbg2-command.XXXXXX") || exit 1
status_file="$command_file.exit"
trap 'rm -f -- "$command_file" "$status_file"' EXIT

cat > "$command_file" <<'STREAMFLOW_WRAPPED_COMMAND'
#!/bin/bash
set -o pipefail
(
{{streamflow_command}}
)
tool_status=$?
printf '%s\n' "$tool_status" > "$0.exit"
exit "$tool_status"
STREAMFLOW_WRAPPED_COMMAND

printf -v wrapped_command '/bin/bash %q' "$command_file"
/opt/slurm/bin/srun /opt/adw/bin/adw run -i quay.io/staphb/wtdbg2:2.5 -c "$wrapped_command"
adw_status=$?

if [ ! -s "$status_file" ]; then
  echo "wtdbg2 service: container command did not record its exit status (ADW exit $adw_status)" >&2
  if [ "$adw_status" -ne 0 ]; then
    exit "$adw_status"
  fi
  exit 1
fi

read -r tool_status < "$status_file"
case "$tool_status" in
  ''|*[!0-9]*)
    echo "wtdbg2 service: invalid container exit status: $tool_status" >&2
    exit 1
    ;;
esac
if [ "$tool_status" -ne 0 ]; then
  echo "wtdbg2 service: container command failed with exit $tool_status (ADW exit $adw_status)" >&2
  exit "$tool_status"
fi
exit "$adw_status"
