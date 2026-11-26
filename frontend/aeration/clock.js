const timezone = "Asia/Shanghai";
const locale = "sv-SE";
const dayOptions = {timeZone: timezone, year: "numeric", month: "2-digit", day: "2-digit"};
const timeOptions = {timeZone: timezone, hour: "2-digit", minute: "2-digit", hourCycle: "h23"};
const dayFormat = new Intl.DateTimeFormat(locale, dayOptions);
const timeFormat = new Intl.DateTimeFormat(locale, timeOptions);

export const day = stamp => dayFormat.format(new Date(stamp));
export const hour = stamp => timeFormat.format(new Date(stamp));
export const localInput = stamp => day(stamp) + "T" + hour(stamp);
export const asStationTime = value => (value.length === 16 ? value + ":00" : value) + "+08:00";
