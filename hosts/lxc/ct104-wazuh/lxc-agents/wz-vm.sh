#!/bin/sh
# Runs on thearchivist. Usage: wz-vm.sh <VMID> <group>
# VM twin of wz-enroll.sh: keyring and enrollment password go over qemu-guest-agent stdin, never argv.
set -e
id=$1; grp=$2; VER=4.14.7-1; PASSF=/root/.wz-enroll.pass
want=$(sha256sum /usr/share/keyrings/wazuh.gpg | cut -d" " -f1)
qm guest exec $id --pass-stdin 1 -- sh -c 'umask 022; cat > /usr/share/keyrings/wazuh.gpg; sha256sum /usr/share/keyrings/wazuh.gpg' < /usr/share/keyrings/wazuh.gpg | grep -q "$want" && echo "keyring ok" || { echo "keyring MISMATCH"; exit 1; }
qm guest exec $id --timeout 600 --pass-stdin 1 -- sh -c "
  set -e; read P || [ -n "\$P" ]
  echo 'deb [signed-by=/usr/share/keyrings/wazuh.gpg] https://packages.wazuh.com/4.x/apt/ stable main' > /etc/apt/sources.list.d/wazuh.list
  apt-get update -qq -o Dir::Etc::sourcelist=sources.list.d/wazuh.list -o Dir::Etc::sourceparts=- -o APT::Get::List-Cleanup=0
  WAZUH_MANAGER=192.168.10.204 WAZUH_AGENT_GROUP=$grp WAZUH_REGISTRATION_PASSWORD=\$P DEBIAN_FRONTEND=noninteractive apt-get install -y -qq wazuh-agent=$VER >/dev/null 2>&1
  apt-mark hold wazuh-agent >/dev/null
  systemctl daemon-reload; systemctl enable --now wazuh-agent >/dev/null 2>&1
  printf '%s ' \$(hostname) \$(dpkg-query -W -f='\${Version}' wazuh-agent) \$(apt-mark showhold | grep -c wazuh-agent)hold \$(systemctl is-active wazuh-agent)
" < $PASSF | grep -E '"(exitcode|out-data|err-data)"'
