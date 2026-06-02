from typing import Self
import numpy as np

from common_types import (
    Float,
    Int
)
HMS = tuple[Float, Float, Float]

_coord_ctypes: tuple[str] = ("hour", "degree")

def normalize_half_period(x: Float, T: Float) -> Float:
    '''
    Map periodic x to [-T/2, T/2)
    '''
    y: Float = np.sign(x)*(abs(x) % T)
    if y > T/2:
        return y - T
    if y < -T/2:
        return T + y
    return y


class Coord():
    """
        Custom legacy class for operations with coordinates
        Hour / Degree notation
    """
    hlim: int = 24
    mlim: int = 60
    slim: int = 60
    
    def __init__(
        self, h: Int, m: Int, s: Float, sign: Int|None, ctype: str="hour"
    ):
        assert ctype in _coord_ctypes, "Unknown type"
        self.ctype: str = ctype
        self.h_alpha: int = 1
        if self.ctype == "degree":
            self.h_alpha = 15
        assert (h >= 0) and (m >= 0) and (s >= 0), (
            "hours/minutes/seconds should be non-negative"
        )
        assert sign is None or sign in (1, -1), (
            "sign should be None, 1 or -1 ({sign})"
        )
        self.sign: Int|None = sign
        rs: Float
        h, m, rs = self.truncate(abs(h), m, s)
        self.h: Int|Float = h
        self.m: Int|Float = m
        self.s: Float = rs
        
    def truncated_integer_division(self, a: Int|Float, b: Int|Float) -> int:
        return int(np.trunc(a / b))
    
    def truncate(self, h: Int|Float, m: Int|Float, s: Int|Float) -> HMS:
        d: int = self.truncated_integer_division(s, self.slim)
        rem_s: Float = s - d*self.slim
        m += d
        d = self.truncated_integer_division(m, self.mlim)
        m = m % self.mlim
        h += d
        d = self.truncated_integer_division(h, self.hlim*self.h_alpha)
        h = h % (self.hlim*self.h_alpha)
        return h, m, rem_s
    
    def full_to_seconds(self) -> Float:
        fs: Float = 0.
        fs += self.h*self.mlim + self.m
        fs = fs*self.slim + self.s
        return fs*self.sign

    def full_to_hd(self) -> Float: #def f2hd(self):
        g: Float = self.full_to_seconds()
        return g / (self.slim * self.mlim)
    
    def __str__(self, round_ndigits: int = 2) -> str:
        sign_char: str
        if self.ctype == "hour" or self.sign is None or self.sign == 0:
            sign_char = ' '
        elif self.sign > 0:
            sign_char = '+'
        else: #self.sign < 0:
            sign_char = '-'
        p: float = 10**round_ndigits
        trunc_s: Float = np.trunc(self.s * p) / p
        return (
            f"{sign_char}{self.h:02d}"
            f":{self.m:02d}"
            f":{trunc_s:02.{round_ndigits}f}"
        )
        
    def __repr__(self):
        return f"{self.ctype}: {self.__str__()}"
    
    def __add__(self, c: Self) -> Self:
        #[h, m, s] = [self.h + c.h, self.m + c.m, self.s + c.s]
        #coo = self.truncate(h, m, s)
        assert self.ctype == c.ctype and type(self.sign) == type(c.sign), (
            f"Inconsistent types {self.ctype} {c.ctype}"
        )
        s1: Float = self.full_to_seconds()
        s2: Float = c.full_to_seconds()
        s3: Float = s1 + s2
        T: Int = self.slim*self.mlim*self.hlim*self.h_alpha
        if self.sign is None or self.ctype == "hour":
            s3 %= T
            return Coord(0, 0, abs(s3), None, ctype=self.ctype)
        s3 = normalize_half_period(s3, T)
        return Coord(0, 0, abs(s3), int(np.sign(s3)), ctype=self.ctype)
    
    def __sub__(self, c: Self) -> Self:
        assert self.ctype == c.ctype, (
            "Inconsistent types {self.ctype} {c.ctype}"
        )
        assert self.ctype == c.ctype and type(self.sign) == type(c.sign), (
            f"Inconsistent types {self.ctype} {c.ctype}"
        )
        s1: Float = self.full_to_seconds()
        s2: Float = c.full_to_seconds()
        s3: Float = s1 - s2
        T: Int = self.slim*self.mlim*self.hlim*self.h_alpha
        if self.sign is None or self.ctype == "hour":
            s3 %= T
            return Coord(0, 0, abs(s3), None, ctype=self.ctype)
        s3 = normalize_half_period(s3, T)
        return Coord(0, 0, abs(s3), int(np.sign(s3)), ctype=self.ctype)

    
    def __div__(self, t: Float) -> Float:
        assert t != 0, "Division by zero"
        s: Float = self.full_to_seconds()
        return abs(s / t)
        
        
        
        
        
        
        
        
        
  
