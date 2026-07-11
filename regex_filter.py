# This file is part of Gajim.
#
# Gajim is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published
# by the Free Software Foundation; version 3 only.
#
# Gajim is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Gajim.  If not, see <http://www.gnu.org/licenses/>.

'''
Regex Filter plugin.

:author: Yann Leboulanger <asterix@lagaule.org>
:since: 23th September 2011
:copyright: Copyright (2011) Yann Leboulanger <asterix@lagaule.org>
:license: GPLv3
'''

import re

from gajim.plugins import GajimPlugin

from gajim.common import ged
from gajim.gtk.conversation.rows.message import MessageRow
from gajim.plugins.plugins_i18n import _


class RegexFilterPlugin(GajimPlugin):

    def init(self):
        self.description = _('Filter messages with regex')
        self.config_dialog = None
        self.gui_extension_points = {
            'add_commands': (self._add_commands, None),
        }
        self._patched = False
        self._original_redraw_content = None
        self._filtered_message_objects = set()

        self.events_handlers = {
            'message-received': (ged.PREGUI1, self._on_message_received),
        }

        self.create_rules()

    def activate(self):
        if self._patched:
            return

        self._original_redraw_content = MessageRow._redraw_content

        def redraw_content(row):
            self._redraw_content(row)

        MessageRow._redraw_content = redraw_content
        self._patched = True

    def deactivate(self):
        if not self._patched:
            return

        MessageRow._redraw_content = self._original_redraw_content
        self._patched = False

    def create_rules(self):
        self.rules = {}
        for num, c in self.config.items():
            self.rules[int(num)] = [re.compile(c[0], re.MULTILINE), c[1]]

    def add_rule(self, search, replace):
        if self.rules:
            num = max(self.rules.keys()) + 1
        else:
            num = 0
        self.config[str(num)] = [search, replace]
        self.create_rules()

    def remove_rule(self, num):
        if num in self.config:
            del self.config[num]
            self.create_rules()
            return True
        return False

    def get_rules(self):
        return self.config

    def _filter_text(self, text):
        if not text:
            return text

        filtered_text = text
        rules_num = sorted(self.rules.keys())
        for num in rules_num:
            rule = self.rules[num]
            filtered_text = rule[0].sub(rule[1], filtered_text)
        return filtered_text

    def _on_message_received(self, event):
        message = event.message
        filtered_text = self._filter_text(message.text)
        if filtered_text == message.text:
            return

        message.text = filtered_text
        self._filtered_message_objects.add(id(message))

    def _redraw_content(self, row):
        message = row._original_message
        original_text = message.text
        original_row_text = row._original_text

        correction = message.get_last_correction()
        original_correction_text = None
        if correction is not None:
            original_correction_text = correction.text

        skip_original_message = id(message) in self._filtered_message_objects

        try:
            if not skip_original_message:
                message.text = self._filter_text(message.text)
                row._original_text = message.text

            if correction is not None:
                correction.text = self._filter_text(correction.text)

            self._original_redraw_content(row)
        finally:
            message.text = original_text
            row._original_text = original_row_text
            if correction is not None:
                correction.text = original_correction_text

    def _add_commands(self, commands):
        parser = commands.make_parser('add_filter', self._add_filter_command)
        parser.add_argument('search')
        parser.add_argument('replace', nargs='+')
        commands.add_command('add_filter', ['chat', 'groupchat', 'pm'], parser)

        parser = commands.make_parser('remove_filter', self._remove_filter_command)
        parser.add_argument('num')
        commands.add_command('remove_filter', ['chat', 'groupchat', 'pm'], parser)

        parser = commands.make_parser('list_filters', self._list_filters_command)
        commands.add_command('list_filters', ['chat', 'groupchat', 'pm'], parser)

    def _add_filter_command(self, args):
        search = args.search
        replace = ' '.join(args.replace)
        self.add_rule(search, replace)
        return _('Added rule to replace %(search)s by %(replace)s' % {
            'search': search, 'replace': replace})

    def _remove_filter_command(self, args):
        if self.remove_rule(args.num):
            return _('Rule number %s removed' % args.num)
        return _('Rule number %s does not exist' % args.num)

    def _list_filters_command(self, args):
        rules = self.get_rules()
        st = ''
        for num, rule in rules.items():
            st += _('%(num)s: %(search)s -> %(replace)s') % {
                'num': num,
                'search': rule[0],
                'replace': rule[1]} + '\n'
        if st:
            return st[:-1]
        else:
            return _('No rule defined')
