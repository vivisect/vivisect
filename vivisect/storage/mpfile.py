import base64
import logging

import msgpack

logger = logging.getLogger(__name__)

loadargs = {'use_list': False, 'raw': False, 'max_buffer_size': 2**32 - 1}
if msgpack.version < (1, 0, 0):
    loadargs['encoding'] = 'utf-8'
else:
    loadargs['strict_map_key'] = False

VSIG = b'MSGVIV'.ljust(8, b'\x00')
SIGCHKBIN = msgpack.packb(VSIG, use_bin_type=False)
SIGCHKNOBIN = msgpack.packb(VSIG, use_bin_type=True)


def vivEventsAppendFile(filename, events):
    with open(filename, 'ab') as f:
        for event in events:
            if event[0] == 20:
                mape = base64.b64encode(event[1][3])
                event = (event[0], (event[1][0], event[1][1], event[1][2], mape))
            msgpack.pack(event, f)


def saveWorkspaceChanges(vw, filename):
    events = vw.exportWorkspaceChanges()
    vivEventsAppendFile(filename, events)


def vivEventsToFile(filename, events):
    with open(filename, 'wb') as f:
        msgpack.pack(VSIG, f )
        for event in events:
            if event[0] == 20:
                mape = base64.b64encode(event[1][3])
                event = (event[0], (event[1][0], event[1][1], event[1][2], mape, event[1][4]))
            msgpack.pack(event, f)


def saveWorkspace(vw, filename):
    events = vw.exportWorkspace()
    vivEventsToFile(filename, events)

def _fix_setmeta(unpacker):
    pass

def vivEventsFromFile(filename):
    events = []
    with open(filename, 'rb') as f:
        unpacker = msgpack.Unpacker(f, **loadargs)
        siggy = next(unpacker)
        sig = None
        if isinstance(siggy, bytes):
            sig = VSIG
        elif isinstance(siggy, str):
            sig = 'MSGVIV\x00\x00'
        else:
            raise Exception('Unknown signature type: %s', type(siggy))

        if siggy != sig:
            logger.warning('Invalid file signature of %s', siggy)
            return events

        while True:
            try:
                event = unpacker.unpack()
            except UnicodeDecodeError:
                # this is for a very specific failure case where we messed up some addional setmetas
                # and had the wrong encoding.
                unpacker.skip()
                breakpoint()
            except msgpack.exceptions.OutOfData:
                break

            if event[0] == 20:
                mape = base64.b64decode(event[1][3])
                if len(event[1]) == 5:
                    event = (event[0], (event[1][0], event[1][1], event[1][2], mape, event[1][4]))
                else:
                    # DEPRECATED:  for loading older MPFILEs
                    event = (event[0], (event[1][0], event[1][1], event[1][2], mape))
            events.append(event)

    return events


def loadWorkspace(vw, filename):
    events = vivEventsFromFile(filename)
    vw.importWorkspace(events)
